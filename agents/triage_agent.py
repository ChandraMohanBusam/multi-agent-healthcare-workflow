"""
Triage Agent: LangGraph subgraph responsible for assessing request priority
and determining whether human review is required.

This is the agent where human-in-the-loop interrupt fires.
Interrupt behavior is config-driven via agent_config.json:
  human_in_the_loop.enabled: true  -> graph compiles with interrupt_before=["triage"]
  human_in_the_loop.enabled: false -> graph runs fully autonomously

The supervisor reads human_review_required from state and routes accordingly.
"""

import json
from pathlib import Path

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import ToolNode

from shared.state import AgentState
from shared.logger import get_logger
from shared.validators import validate_triage_input
from tools.triage_tools import TRIAGE_TOOLS

logger = get_logger("triage_agent")

_config = None


def _load_config() -> dict:
    global _config
    if _config is None:
        config_path = Path(__file__).parent.parent / "agent_config.json"
        with open(config_path, "r") as f:
            _config = json.load(f)
    return _config


TRIAGE_SYSTEM_PROMPT = """You are the Triage Agent in a healthcare workflow system.

Your sole responsibility is to:
1. Retrieve the current queue status using get_queue_status
2. Assess priority using assess_priority based on request type, plan type, and urgency
3. Update the queue with the assessed priority using update_priority_in_queue
4. Return priority level and whether human review is required

You only use the tools provided to you. You do not validate intake fields,
check eligibility, or send notifications. Those belong to other specialized agents.

Always call get_queue_status first, then assess_priority, then update_priority_in_queue.
"""


def triage_node(state: AgentState) -> dict:
    """
    Main triage agent node.
    Assesses priority and flags human review if required.
    """
    correlation_id = state.get("correlation_id", "unknown")
    patient_id = state.get("patient_id", "unknown")

    logger.info("triage_agent_start", correlation_id=correlation_id,
                patient_id=patient_id)

    errors = validate_triage_input(state)
    if errors:
        logger.error("triage_agent_validation_failed",
                     correlation_id=correlation_id, errors=errors)
        return {
            "workflow_status": "failed",
            "next": "rollback",
            "error_message": f"Triage validation failed: {'; '.join(errors)}",
        }

    config = _load_config()
    llm_config = config.get("llm", {})

    llm = ChatOpenAI(
        model=llm_config.get("model", "gpt-4o"),
        temperature=llm_config.get("temperature", 0),
    ).bind_tools(TRIAGE_TOOLS)

    eligibility_details = state.get("eligibility_details", {})
    extracted_fields = state.get("extracted_fields", {})
    urgency_flag = extracted_fields.get("urgency_flag", False)

    messages = [
        SystemMessage(content=TRIAGE_SYSTEM_PROMPT),
        {
            "role": "user",
            "content": (
                f"Assess triage priority for this request:\n"
                f"patient_id: {patient_id}\n"
                f"request_type: {state.get('request_type')}\n"
                f"eligibility_details: {json.dumps(eligibility_details)}\n"
                f"urgency_flag: {urgency_flag}\n"
                f"correlation_id: {correlation_id}"
            ),
        },
    ]

    try:
        response = llm.invoke(messages)
        tool_calls = response.tool_calls if hasattr(response, "tool_calls") else []

        priority = None
        triage_reason = None
        human_review_required = False

        for tool_call in tool_calls:
            if tool_call["name"] == "assess_priority":
                from tools.triage_tools import assess_priority
                result = assess_priority.invoke(tool_call["args"])
                priority = result.get("priority")
                triage_reason = result.get("reason")
                human_review_required = result.get("human_review_required", False)

            elif tool_call["name"] == "update_priority_in_queue":
                from tools.triage_tools import update_priority_in_queue
                update_priority_in_queue.invoke(tool_call["args"])

        if not priority:
            priority = "medium"
            triage_reason = "Default priority assigned, assess_priority tool not called"

        if human_review_required:
            next_step = "awaiting_human_review"
            workflow_status = "awaiting_human_review"
        else:
            next_step = "notifier_agent"
            workflow_status = "triage_complete"

        logger.info("triage_agent_complete", correlation_id=correlation_id,
                    patient_id=patient_id, priority=priority,
                    human_review_required=human_review_required)

        return {
            "priority": priority,
            "triage_reason": triage_reason,
            "human_review_required": human_review_required,
            "workflow_status": workflow_status,
            "next": next_step,
        }

    except Exception as exc:
        logger.error("triage_agent_exception", correlation_id=correlation_id,
                     patient_id=patient_id, error=str(exc))
        return {
            "workflow_status": "failed",
            "next": "rollback",
            "error_message": str(exc),
        }


def build_triage_agent():
    """
    Build and compile the triage agent subgraph.
    Human-in-the-loop interrupt is config-driven:
      - enabled: true  -> compiled with interrupt_before=["triage"]
      - enabled: false -> compiled without interrupt
    """
    config = _load_config()
    hitl_config = config.get("human_in_the_loop", {})
    hitl_enabled = hitl_config.get("enabled", True)

    graph = StateGraph(AgentState)
    graph.add_node("triage", triage_node)
    graph.add_node("tools", ToolNode(TRIAGE_TOOLS))
    graph.set_entry_point("triage")
    graph.add_edge("triage", END)

    checkpointer = MemorySaver()

    if hitl_enabled:
        logger.info("triage_agent_compiled_with_interrupt",
                    correlation_id="system",
                    interrupt_before=["triage"])
        return graph.compile(
            checkpointer=checkpointer,
            interrupt_before=["triage"],
        )

    logger.info("triage_agent_compiled_autonomous", correlation_id="system")
    return graph.compile(checkpointer=checkpointer)


triage_agent = build_triage_agent()
