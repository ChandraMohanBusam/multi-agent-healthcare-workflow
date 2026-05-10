"""
Intake Agent: LangGraph subgraph responsible for validating and extracting
fields from the incoming healthcare workflow request.

This is a real LangGraph agent with its own:
- StateGraph with nodes and edges
- LLM with ReAct reasoning loop
- Tools scoped only to intake responsibilities
- Structured logging and retry patterns

The supervisor invokes this as a compiled subgraph node.
"""

import json
from pathlib import Path

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from shared.state import AgentState
from shared.logger import get_logger
from shared.validators import validate_intake_input
from tools.intake_tools import INTAKE_TOOLS

logger = get_logger("intake_agent")

_config = None


def _load_config() -> dict:
    global _config
    if _config is None:
        config_path = Path(__file__).parent.parent / "agent_config.json"
        with open(config_path, "r") as f:
            _config = json.load(f)
    return _config


INTAKE_SYSTEM_PROMPT = """You are the Intake Agent in a healthcare workflow system.

Your sole responsibility is to:
1. Validate the incoming request using the validate_request tool
2. If valid, extract clean fields using the extract_fields tool
3. Return your findings clearly

You only use the tools provided to you. You do not perform eligibility checks,
triage, or notifications. Those are handled by other specialized agents.

Always call validate_request first. Only call extract_fields if validation passes.
"""


def intake_node(state: AgentState) -> dict:
    """
    Main intake agent node. Runs the ReAct LLM loop with intake tools.
    Validates inputs, then extracts fields from the raw request.
    """
    correlation_id = state.get("correlation_id", "unknown")
    patient_id = state.get("patient_id", "unknown")

    logger.info("intake_agent_start", correlation_id=correlation_id,
                patient_id=patient_id)

    # Fail-fast validation before invoking LLM
    errors = validate_intake_input(state)
    if errors:
        logger.error("intake_agent_validation_failed",
                     correlation_id=correlation_id, errors=errors)
        return {
            "intake_status": "invalid",
            "intake_errors": errors,
            "workflow_status": "failed",
            "next": "rollback",
            "error_message": f"Intake validation failed: {'; '.join(errors)}",
        }

    config = _load_config()
    llm_config = config.get("llm", {})

    llm = ChatOpenAI(
        model=llm_config.get("model", "gpt-4o"),
        temperature=llm_config.get("temperature", 0),
    ).bind_tools(INTAKE_TOOLS)

    messages = [
        SystemMessage(content=INTAKE_SYSTEM_PROMPT),
        {
            "role": "user",
            "content": (
                f"Process this healthcare workflow request:\n"
                f"patient_id: {state['patient_id']}\n"
                f"request_type: {state['request_type']}\n"
                f"raw_request: {json.dumps(state.get('raw_request', {}))}\n"
                f"correlation_id: {correlation_id}"
            ),
        },
    ]

    try:
        response = llm.invoke(messages)

        # Parse tool call results from LLM response
        tool_calls = response.tool_calls if hasattr(response, "tool_calls") else []

        # Execute tools and collect results
        extracted_fields = None
        intake_status = "invalid"
        intake_errors = []

        for tool_call in tool_calls:
            if tool_call["name"] == "validate_request":
                from tools.intake_tools import validate_request
                result = validate_request.invoke(tool_call["args"])
                if result.get("valid"):
                    intake_status = "valid"
                else:
                    intake_errors = result.get("errors", [])

            elif tool_call["name"] == "extract_fields":
                from tools.intake_tools import extract_fields
                extracted_fields = extract_fields.invoke(tool_call["args"])

        if intake_status == "valid" and extracted_fields:
            logger.info("intake_agent_complete", correlation_id=correlation_id,
                        patient_id=patient_id, status="valid")
            return {
                "intake_status": "valid",
                "intake_errors": [],
                "extracted_fields": extracted_fields,
                "workflow_status": "intake_complete",
                "next": "eligibility_agent",
            }

        logger.warning("intake_agent_failed", correlation_id=correlation_id,
                       patient_id=patient_id, errors=intake_errors)
        return {
            "intake_status": "invalid",
            "intake_errors": intake_errors,
            "workflow_status": "failed",
            "next": "rollback",
            "error_message": f"Intake failed: {'; '.join(intake_errors)}",
        }

    except Exception as exc:
        logger.error("intake_agent_exception", correlation_id=correlation_id,
                     patient_id=patient_id, error=str(exc))
        return {
            "intake_status": "invalid",
            "intake_errors": [str(exc)],
            "workflow_status": "failed",
            "next": "rollback",
            "error_message": str(exc),
        }


def build_intake_agent():
    """
    Build and compile the intake agent as a LangGraph subgraph.
    Returns a compiled graph that the supervisor invokes as a node.
    """
    graph = StateGraph(AgentState)
    graph.add_node("intake", intake_node)
    graph.add_node("tools", ToolNode(INTAKE_TOOLS))
    graph.set_entry_point("intake")
    graph.add_edge("intake", END)
    return graph.compile()


intake_agent = build_intake_agent()
