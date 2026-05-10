"""
Tools for the Eligibility Agent.
Responsibilities: check patient insurance eligibility and coverage details.
Scoped exclusively to the eligibility agent.
"""

from datetime import date
from langchain_core.tools import tool

from shared.db import get_eligibility
from shared.logger import get_logger

logger = get_logger("eligibility_tools")


@tool
def check_eligibility(patient_id: str, correlation_id: str) -> dict:
    """
    Check whether the patient has active insurance coverage.

    Returns:
        dict with keys: eligible (bool), reason (str), details (dict)
    """
    logger.info("check_eligibility_start", correlation_id=correlation_id,
                patient_id=patient_id)

    record = get_eligibility(patient_id, correlation_id)

    if not record:
        logger.warning("check_eligibility_no_record",
                       correlation_id=correlation_id, patient_id=patient_id)
        return {
            "eligible": False,
            "reason": "No eligibility record found for this patient",
            "details": {},
        }

    if not record.get("eligible", False):
        logger.info("check_eligibility_ineligible",
                    correlation_id=correlation_id, patient_id=patient_id)
        return {
            "eligible": False,
            "reason": "Patient is marked ineligible in the system",
            "details": record,
        }

    coverage_end_str = record.get("coverage_end", "")
    if coverage_end_str:
        try:
            coverage_end = date.fromisoformat(coverage_end_str)
            if coverage_end < date.today():
                logger.info("check_eligibility_expired",
                            correlation_id=correlation_id,
                            patient_id=patient_id,
                            coverage_end=coverage_end_str)
                return {
                    "eligible": False,
                    "reason": f"Coverage expired on {coverage_end_str}",
                    "details": record,
                }
        except ValueError:
            pass

    logger.info("check_eligibility_eligible", correlation_id=correlation_id,
                patient_id=patient_id, plan_type=record.get("plan_type"))
    return {
        "eligible": True,
        "reason": "Patient has active coverage",
        "details": record,
    }


@tool
def get_patient_record(patient_id: str, correlation_id: str) -> dict:
    """
    Retrieve full eligibility details for a patient.
    Used when the agent needs coverage specifics (plan type, copay)
    to inform triage priority downstream.

    Returns:
        dict with eligibility details or empty dict if not found
    """
    logger.info("get_patient_record_start", correlation_id=correlation_id,
                patient_id=patient_id)

    record = get_eligibility(patient_id, correlation_id)
    if not record:
        logger.warning("get_patient_record_not_found",
                       correlation_id=correlation_id, patient_id=patient_id)
        return {}

    logger.info("get_patient_record_found", correlation_id=correlation_id,
                patient_id=patient_id)
    return record


ELIGIBILITY_TOOLS = [check_eligibility, get_patient_record]
