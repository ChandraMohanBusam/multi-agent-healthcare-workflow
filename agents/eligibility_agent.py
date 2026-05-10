"""
Eligibility Agent: LangGraph subgraph responsible for checking
patient insurance eligibility and retrieving coverage details.

Invoked by the supervisor after intake completes successfully.
Only receives eligibility-scoped tools.
"""

import json
from pathlib import Path

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from shared.state import AgentState
from shared.logger import get_logger
from shared.validators import validate_eligibility_input
from tools.eligibility_tools import ELIGIBILITY_TOOLS

logger = get_logger("eligibility_agent")

_config = None


def _load_config() -> dict:
    global _config
    if _config is None:
        config_path = Path(__file__).parent.parent / "agent_config.json"
        with open(config_path, "r") as f:
            _config = json.load(f)
    return _config


ELIGIBILITY_SYSTEM_PROMPT = """You are the Eligibility Agent in a healthcare workflow system.

Your sole responsibility is to:
1. Check whether the patient has active insurance coverage using check_eligibility
2. Retrieve full eligibility details using get_patient_record
3. Return a clear eligibility determination with supporting details

You only use the tools provided to you. You do not validate intake fields,
perform triage, or send notifications. Those belong to other specialized agents.

Always call check_eligibility first. Then call get_patient_record to retrieve
full coverage details for downstream triage decisions.
"""


def eligibility_node(state: AgentState) -> dict:
    """
    Main eligibility agent node.
    Checks coverage and retrieves plan details.
    """
    correlation_id = state.get("correlation_id", "unknown")
    patient_id = state.get("patient_id", "unknown")

    logger.info("eligibility_agent_start", correlation_id=correlation_id,
                patient_id=patient_id)

    errors = validate_eligibility_input(state)
    if errors:
        logger.error("eligibility_agent_validation_failed",
                     correlation_id=correlation_id, errors=errors)
        return {
            "eligibility_status": "error",
            "workflow_status": "failed",
            "next": "rollback",
            "error_message": f"Eligibility validation failed: {'; '.join(errors)}",
        }

    config = _load_config()
    llm_config = config.get("llm", {})

    llm = ChatOpenAI(
        model=llm_config.get("model", "gpt-4o"),
        temperature=llm_config.get("temperature", 0),
    ).bind_tools(ELIGIBILITY_TOOLS)

    messages = [
        SystemMessage(content=ELIGIBILITY_SYSTEM_PROMPT),
        {
            "role": "user",
            "content": (
                f"Check eligibility for this patient:\n"
                f"patient_id: {patient_id}\n"
                f"correlation_id: {correlation_id}"
            ),
        },
    ]

    try:
        response = llm.invoke(messages)
        tool_calls = response.tool_calls if hasattr(response, "tool_calls") else []

        eligibility_result = None
        eligibility_details = {}

        for tool_call in tool_calls:
            if tool_call["name"] == "check_eligibility":
                from tools.eligibility_tools import check_eligibility
                eligibility_result = check_eligibility.invoke(tool_call["args"])

            elif tool_call["name"] == "get_patient_record":
                from tools.eligibility_tools import get_patient_record
                eligibility_details = get_patient_record.invoke(tool_call["args"])

        if eligibility_result and eligibility_result.get("eligible"):
            logger.info("eligibility_agent_complete", correlation_id=correlation_id,
                        patient_id=patient_id, status="eligible")
            return {
                "eligibility_status": "eligible",
                "eligibility_details": eligibility_details or eligibility_result.get("details", {}),
                "workflow_status": "eligibility_complete",
                "next": "triage_agent",
            }

        reason = eligibility_result.get("reason", "Unknown") if eligibility_result else "No result"
        logger.info("eligibility_agent_ineligible", correlation_id=correlation_id,
                    patient_id=patient_id, reason=reason)
        return {
            "eligibility_status": "ineligible",
            "eligibility_details": eligibility_result.get("details", {}) if eligibility_result else {},
            "workflow_status": "eligibility_complete",
            "next": "notifier_agent",
            "error_message": f"Patient ineligible: {reason}",
        }

    except Exception as exc:
        logger.error("eligibility_agent_exception", correlation_id=correlation_id,
                     patient_id=patient_id, error=str(exc))
        return {
            "eligibility_status": "error",
            "workflow_status": "failed",
            "next": "rollback",
            "error_message": str(exc),
        }


def build_eligibility_agent():
    graph = StateGraph(AgentState)
    graph.add_node("eligibility", eligibility_node)
    graph.add_node("tools", ToolNode(ELIGIBILITY_TOOLS))
    graph.set_entry_point("eligibility")
    graph.add_edge("eligibility", END)
    return graph.compile()


eligibility_agent = build_eligibility_agent()
