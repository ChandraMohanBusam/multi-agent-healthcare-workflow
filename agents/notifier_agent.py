"""
Notifier Agent: LangGraph subgraph responsible for sending workflow
completion notifications and writing the audit log.

This is the final agent in the workflow. It runs regardless of whether
the patient was eligible or ineligible, providing a consistent audit trail.
"""

import json
from pathlib import Path

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from shared.state import AgentState
from shared.logger import get_logger
from shared.validators import validate_notifier_input
from tools.notifier_tools import NOTIFIER_TOOLS

logger = get_logger("notifier_agent")

_config = None


def _load_config() -> dict:
    global _config
    if _config is None:
        config_path = Path(__file__).parent.parent / "agent_config.json"
        with open(config_path, "r") as f:
            _config = json.load(f)
    return _config


NOTIFIER_SYSTEM_PROMPT = """You are the Notifier Agent in a healthcare workflow system.

Your sole responsibility is to:
1. Send a workflow completion notification using send_notification
2. Write an audit log entry using log_audit

You only use the tools provided to you. You do not validate intake,
check eligibility, or assess triage priority.

Always call send_notification first, then log_audit.
Include all available workflow context in both calls.
"""


def notifier_node(state: AgentState) -> dict:
    """
    Main notifier agent node.
    Sends notification and writes audit log.
    """
    correlation_id = state.get("correlation_id", "unknown")
    patient_id = state.get("patient_id", "unknown")

    logger.info("notifier_agent_start", correlation_id=correlation_id,
                patient_id=patient_id)

    errors = validate_notifier_input(state)
    if errors:
        logger.error("notifier_agent_validation_failed",
                     correlation_id=correlation_id, errors=errors)
        return {
            "notification_status": "failed",
            "audit_logged": False,
            "workflow_status": "failed",
            "error_message": f"Notifier validation failed: {'; '.join(errors)}",
        }

    config = _load_config()
    llm_config = config.get("llm", {})

    llm = ChatOpenAI(
        model=llm_config.get("model", "gpt-4o"),
        temperature=llm_config.get("temperature", 0),
    ).bind_tools(NOTIFIER_TOOLS)

    extracted_fields = state.get("extracted_fields", {})
    patient_name = extracted_fields.get("patient_name", "Unknown")

    messages = [
        SystemMessage(content=NOTIFIER_SYSTEM_PROMPT),
        {
            "role": "user",
            "content": (
                f"Send notification and audit log for this completed workflow:\n"
                f"patient_id: {patient_id}\n"
                f"patient_name: {patient_name}\n"
                f"request_type: {state.get('request_type')}\n"
                f"priority: {state.get('priority', 'N/A')}\n"
                f"eligibility_status: {state.get('eligibility_status')}\n"
                f"workflow_status: {state.get('workflow_status')}\n"
                f"human_review_decision: {state.get('human_review_decision', 'N/A')}\n"
                f"session_id: {state.get('session_id')}\n"
                f"correlation_id: {correlation_id}"
            ),
        },
    ]

    try:
        response = llm.invoke(messages)
        tool_calls = response.tool_calls if hasattr(response, "tool_calls") else []

        notification_status = "failed"
        notification_channel = "log"
        audit_logged = False

        for tool_call in tool_calls:
            if tool_call["name"] == "send_notification":
                from tools.notifier_tools import send_notification
                result = send_notification.invoke(tool_call["args"])
                notification_status = "sent" if result.get("success") else "failed"
                notification_channel = result.get("channel", "log")

            elif tool_call["name"] == "log_audit":
                from tools.notifier_tools import log_audit
                audit_result = log_audit.invoke(tool_call["args"])
                audit_logged = audit_result.get("logged", False)

        logger.info("notifier_agent_complete", correlation_id=correlation_id,
                    patient_id=patient_id, notification_status=notification_status,
                    audit_logged=audit_logged)

        return {
            "notification_status": notification_status,
            "notification_channel": notification_channel,
            "audit_logged": audit_logged,
            "workflow_status": "completed",
        }

    except Exception as exc:
        logger.error("notifier_agent_exception", correlation_id=correlation_id,
                     patient_id=patient_id, error=str(exc))
        return {
            "notification_status": "failed",
            "audit_logged": False,
            "workflow_status": "failed",
            "error_message": str(exc),
        }


def build_notifier_agent():
    graph = StateGraph(AgentState)
    graph.add_node("notifier", notifier_node)
    graph.add_node("tools", ToolNode(NOTIFIER_TOOLS))
    graph.set_entry_point("notifier")
    graph.add_edge("notifier", END)
    return graph.compile()


notifier_agent = build_notifier_agent()
