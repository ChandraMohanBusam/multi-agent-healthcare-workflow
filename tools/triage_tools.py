"""
Tools for the Triage Agent.
Responsibilities: assess request priority and determine if human review is needed.
This is the agent where human-in-the-loop interrupt fires (config-driven).
Scoped exclusively to the triage agent.
"""

from langchain_core.tools import tool

from shared.db import get_queue_entry, update_queue_priority
from shared.logger import get_logger
from shared.mock_data import HIGH_PRIORITY_CONDITIONS, HUMAN_REVIEW_REQUIRED_PATIENTS

logger = get_logger("triage_tools")


@tool
def assess_priority(
    patient_id: str,
    request_type: str,
    eligibility_details: dict,
    urgency_flag: bool,
    correlation_id: str,
) -> dict:
    """
    Assess the priority level for this workflow request.
    Priority is determined by: request type, plan type, urgency flag,
    and whether the patient is flagged for mandatory human review.

    Returns:
        dict with keys: priority (high/medium/low), reason (str),
                        human_review_required (bool)
    """
    logger.info("assess_priority_start", correlation_id=correlation_id,
                patient_id=patient_id, request_type=request_type,
                urgency_flag=urgency_flag)

    plan_type = eligibility_details.get("plan_type", "")
    human_review_required = patient_id in HUMAN_REVIEW_REQUIRED_PATIENTS

    if urgency_flag:
        priority = "high"
        reason = "Urgency flag set on request"
    elif (request_type, plan_type) in HIGH_PRIORITY_CONDITIONS:
        priority = "high"
        reason = f"Prior authorization required for {plan_type} plan"
    elif request_type == "referral":
        priority = "low"
        reason = "Referral requests are standard priority"
    else:
        priority = "medium"
        reason = "Standard processing priority"

    if human_review_required:
        reason += " | Flagged for mandatory human review"

    logger.info("assess_priority_complete", correlation_id=correlation_id,
                patient_id=patient_id, priority=priority,
                human_review_required=human_review_required)

    return {
        "priority": priority,
        "reason": reason,
        "human_review_required": human_review_required,
    }


@tool
def get_queue_status(patient_id: str, correlation_id: str) -> dict:
    """
    Retrieve the current queue entry status for the patient.
    Used by triage to check existing queue depth and context.

    Returns:
        dict with queue entry details or empty dict if not found
    """
    logger.info("get_queue_status_start", correlation_id=correlation_id,
                patient_id=patient_id)

    entry = get_queue_entry(patient_id, correlation_id)
    if not entry:
        logger.info("get_queue_status_not_found", correlation_id=correlation_id,
                    patient_id=patient_id)
        return {}

    logger.info("get_queue_status_found", correlation_id=correlation_id,
                patient_id=patient_id, queue_id=entry.get("queue_id"))
    return entry


@tool
def update_priority_in_queue(
    patient_id: str,
    priority: str,
    correlation_id: str,
) -> dict:
    """
    Persist the assessed priority back to the workflow queue.

    Returns:
        dict with keys: success (bool), message (str)
    """
    logger.info("update_priority_start", correlation_id=correlation_id,
                patient_id=patient_id, priority=priority)

    success = update_queue_priority(patient_id, priority, correlation_id)

    if success:
        logger.info("update_priority_success", correlation_id=correlation_id,
                    patient_id=patient_id, priority=priority)
        return {"success": True, "message": f"Priority updated to {priority}"}

    logger.warning("update_priority_failed", correlation_id=correlation_id,
                   patient_id=patient_id)
    return {"success": False, "message": "No pending queue entry found to update"}


TRIAGE_TOOLS = [assess_priority, get_queue_status, update_priority_in_queue]
