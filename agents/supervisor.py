"""
Supervisor: The main LangGraph orchestrator for the healthcare workflow.

The supervisor is a StateGraph that:
- Holds the shared AgentState across all agent handoffs
- Invokes each compiled subgraph as a named node
- Uses conditional edges to decide routing based on live state
- Contains health check node and rollback node
- Persists state via MemorySaver + Redis session memory
- Human-in-the-loop interrupt fires inside triage_agent (config-driven)

Workflow routing:
  START
    -> intake_agent
        -> eligibility_agent   (if intake_status == valid)
        -> rollback            (if intake_status == invalid)
    -> eligibility_agent
        -> triage_agent        (if eligibility_status == eligible)
        -> notifier_agent      (if eligibility_status == ineligible)
        -> rollback            (if eligibility_status == error)
    -> triage_agent
        -> health_check        (after triage completes)
    -> health_check
        -> notifier_agent      (if health check passes)
        -> rollback            (if health check fails)
    -> notifier_agent
        -> END
    -> rollback
        -> END
"""

import json
import uuid
from pathlib import Path

from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.memory import MemorySaver

from shared.state import AgentState
from shared.logger import get_logger
from memory.session import save_session, load_session

logger = get_logger("supervisor")

_config = None


def _load_config() -> dict:
    global _config
    if _config is None:
        config_path = Path(__file__).parent.parent / "agent_config.json"
        with open(config_path, "r") as f:
            _config = json.load(f)
    return _config


# --- Routing functions (conditional edges) ---

def route_after_intake(state: AgentState) -> str:
    """Route after intake agent completes."""
    next_step = state.get("next") or "rollback"
    logger.info("route_after_intake", correlation_id=state.get("correlation_id"),
                next_step=next_step, intake_status=state.get("intake_status"))
    return next_step


def route_after_eligibility(state: AgentState) -> str:
    """Route after eligibility agent completes."""
    next_step = state.get("next") or "rollback"
    logger.info("route_after_eligibility",
                correlation_id=state.get("correlation_id"),
                next_step=next_step,
                eligibility_status=state.get("eligibility_status"))
    return next_step


def route_after_triage(state: AgentState) -> str:
    """Route after triage agent completes."""
    next_step = state.get("next") or "health_check"
    # Always go through health_check after triage
    logger.info("route_after_triage", correlation_id=state.get("correlation_id"),
                next_step="health_check", priority=state.get("priority"))
    return "health_check"


def route_after_health_check(state: AgentState) -> str:
    """Route after health check node."""
    next_step = state.get("next") or "rollback"
    logger.info("route_after_health_check",
                correlation_id=state.get("correlation_id"),
                next_step=next_step)
    return next_step


# --- Health check node ---

def health_check_node(state: AgentState) -> dict:
    """
    Health check node: verifies the workflow state is consistent
    before proceeding to notification.
    Checks that all required fields are populated by upstream agents.
    """
    correlation_id = state.get("correlation_id", "unknown")
    logger.info("health_check_start", correlation_id=correlation_id)

    issues = []

    if not state.get("intake_status"):
        issues.append("intake_status missing")
    if not state.get("eligibility_status"):
        issues.append("eligibility_status missing")
    if state.get("eligibility_status") == "eligible" and not state.get("priority"):
        issues.append("priority missing for eligible patient")
    if not state.get("extracted_fields"):
        issues.append("extracted_fields missing")

    if issues:
        logger.error("health_check_failed", correlation_id=correlation_id,
                     issues=issues)
        return {
            "workflow_status": "failed",
            "next": "rollback",
            "error_message": f"Health check failed: {'; '.join(issues)}",
        }

    logger.info("health_check_passed", correlation_id=correlation_id)
    return {"next": "notifier_agent"}


# --- Rollback node ---

def rollback_node(state: AgentState) -> dict:
    """
    Rollback node: logs the failure, saves final state snapshot,
    and marks the workflow as rolled_back.
    """
    correlation_id = state.get("correlation_id", "unknown")
    patient_id = state.get("patient_id", "unknown")
    error = state.get("error_message", "Unknown error")

    logger.error("workflow_rollback", correlation_id=correlation_id,
                 patient_id=patient_id, error_message=error,
                 workflow_status=state.get("workflow_status"))

    save_session(
        session_id=state.get("session_id", correlation_id),
        state={**state, "workflow_status": "rolled_back"},
        correlation_id=correlation_id,
    )

    return {"workflow_status": "rolled_back"}


# --- Supervisor wrappers for each subgraph ---

def run_intake(state: AgentState) -> dict:
    from agents.intake_agent import intake_agent
    correlation_id = state.get("correlation_id", "unknown")
    logger.info("supervisor_invoking_intake", correlation_id=correlation_id)
    result = intake_agent.invoke(state)
    save_session(state.get("session_id", correlation_id), result, correlation_id)
    return result


def run_eligibility(state: AgentState) -> dict:
    from agents.eligibility_agent import eligibility_agent
    correlation_id = state.get("correlation_id", "unknown")
    logger.info("supervisor_invoking_eligibility", correlation_id=correlation_id)
    result = eligibility_agent.invoke(state)
    save_session(state.get("session_id", correlation_id), result, correlation_id)
    return result


def run_triage(state: AgentState) -> dict:
    from agents.triage_agent import triage_agent
    correlation_id = state.get("correlation_id", "unknown")
    config = _load_config()
    thread_id = state.get("session_id", correlation_id)

    logger.info("supervisor_invoking_triage", correlation_id=correlation_id)

    hitl_enabled = config.get("human_in_the_loop", {}).get("enabled", True)

    if hitl_enabled:
        # First invoke: graph pauses at interrupt_before=["triage"]
        triage_agent.invoke(state, config={"configurable": {"thread_id": thread_id}})

        logger.info("triage_awaiting_human_review",
                    correlation_id=correlation_id,
                    message="Workflow paused. Call resume_triage(thread_id, decision) to continue.")

        return {
            "workflow_status": "awaiting_human_review",
            "next": "awaiting_human_review",
        }

    result = triage_agent.invoke(
        state,
        config={"configurable": {"thread_id": thread_id}}
    )
    save_session(thread_id, result, correlation_id)
    return result


def resume_triage(thread_id: str, human_decision: str, state: AgentState) -> dict:
    """
    Resume the triage agent after human review.
    Called externally after a human provides their decision.

    Args:
        thread_id: The session/thread ID to resume from checkpoint
        human_decision: "approved", "rejected", or "escalated"
        state: Current AgentState (used to get correlation_id)
    """
    from agents.triage_agent import triage_agent
    correlation_id = state.get("correlation_id", "unknown")

    logger.info("triage_human_review_received",
                correlation_id=correlation_id,
                thread_id=thread_id,
                human_decision=human_decision)

    updated_state = {**state, "human_review_decision": human_decision}
    result = triage_agent.invoke(
        None,
        config={"configurable": {"thread_id": thread_id}}
    )
    save_session(thread_id, result, correlation_id)
    return result


def run_notifier(state: AgentState) -> dict:
    from agents.notifier_agent import notifier_agent
    correlation_id = state.get("correlation_id", "unknown")
    logger.info("supervisor_invoking_notifier", correlation_id=correlation_id)
    result = notifier_agent.invoke(state)
    save_session(state.get("session_id", correlation_id), result, correlation_id)
    return result


# --- Build the supervisor graph ---

def build_supervisor():
    graph = StateGraph(AgentState)

    graph.add_node("intake_agent", run_intake)
    graph.add_node("eligibility_agent", run_eligibility)
    graph.add_node("triage_agent", run_triage)
    graph.add_node("health_check", health_check_node)
    graph.add_node("notifier_agent", run_notifier)
    graph.add_node("rollback", rollback_node)

    graph.add_edge(START, "intake_agent")

    graph.add_conditional_edges(
        "intake_agent",
        route_after_intake,
        {
            "eligibility_agent": "eligibility_agent",
            "rollback": "rollback",
        },
    )

    graph.add_conditional_edges(
        "eligibility_agent",
        route_after_eligibility,
        {
            "triage_agent": "triage_agent",
            "notifier_agent": "notifier_agent",
            "rollback": "rollback",
        },
    )

    graph.add_conditional_edges(
        "triage_agent",
        route_after_triage,
        {
            "health_check": "health_check",
        },
    )

    graph.add_conditional_edges(
        "health_check",
        route_after_health_check,
        {
            "notifier_agent": "notifier_agent",
            "rollback": "rollback",
        },
    )

    graph.add_edge("notifier_agent", END)
    graph.add_edge("rollback", END)

    checkpointer = MemorySaver()
    return graph.compile(checkpointer=checkpointer)


supervisor = build_supervisor()


def run_workflow(
    patient_id: str,
    request_type: str,
    raw_request: dict,
) -> AgentState:
    """
    Entry point to run the full healthcare workflow.

    Args:
        patient_id: Patient identifier
        request_type: Type of request (prior_authorization, referral, etc.)
        raw_request: Raw incoming request payload

    Returns:
        Final AgentState after workflow completes
    """
    correlation_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    logger.info("workflow_started", correlation_id=correlation_id,
                session_id=session_id, patient_id=patient_id,
                request_type=request_type)

    initial_state: AgentState = {
        "patient_id": patient_id,
        "request_type": request_type,
        "raw_request": raw_request,
        "correlation_id": correlation_id,
        "session_id": session_id,
        "intake_status": None,
        "intake_errors": None,
        "extracted_fields": None,
        "eligibility_status": None,
        "eligibility_details": None,
        "priority": None,
        "triage_reason": None,
        "human_review_required": None,
        "human_review_decision": None,
        "notification_status": None,
        "notification_channel": None,
        "audit_logged": None,
        "next": None,
        "workflow_status": "started",
        "error_message": None,
        "retry_count": 0,
    }

    save_session(session_id, initial_state, correlation_id)

    final_state = supervisor.invoke(
        initial_state,
        config={"configurable": {"thread_id": session_id}},
    )

    logger.info("workflow_completed", correlation_id=correlation_id,
                session_id=session_id, patient_id=patient_id,
                workflow_status=final_state.get("workflow_status"),
                priority=final_state.get("priority"),
                notification_status=final_state.get("notification_status"))

    return final_state
