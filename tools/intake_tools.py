"""
Tools for the Intake Agent.
Responsibilities: validate the incoming request and extract clean fields.
These tools are scoped exclusively to the intake agent. No other agent
receives these tools, enforcing role-based tool access.
"""

from langchain_core.tools import tool

from shared.db import get_patient
from shared.logger import get_logger
from shared.validators import validate_intake_input

logger = get_logger("intake_tools")


@tool
def validate_request(
    patient_id: str,
    request_type: str,
    raw_request: dict,
    correlation_id: str,
) -> dict:
    """
    Validate the incoming workflow request.
    Checks patient_id format, request_type against allowed values,
    and confirms the patient exists in the database.

    Returns:
        dict with keys: valid (bool), errors (list[str])
    """
    logger.info("validate_request_start", correlation_id=correlation_id,
                patient_id=patient_id, request_type=request_type)

    errors = validate_intake_input({
        "patient_id": patient_id,
        "request_type": request_type,
        "raw_request": raw_request,
        "correlation_id": correlation_id,
    })

    if errors:
        logger.warning("validate_request_failed", correlation_id=correlation_id,
                       errors=errors)
        return {"valid": False, "errors": errors}

    patient = get_patient(patient_id, correlation_id)
    if not patient:
        error = f"Patient '{patient_id}' not found in the system"
        logger.warning("validate_request_patient_not_found",
                       correlation_id=correlation_id, patient_id=patient_id)
        return {"valid": False, "errors": [error]}

    if patient.get("status") != "active":
        error = f"Patient '{patient_id}' is not active (status: {patient.get('status')})"
        logger.warning("validate_request_patient_inactive",
                       correlation_id=correlation_id, patient_id=patient_id)
        return {"valid": False, "errors": [error]}

    logger.info("validate_request_success", correlation_id=correlation_id,
                patient_id=patient_id)
    return {"valid": True, "errors": []}


@tool
def extract_fields(
    patient_id: str,
    request_type: str,
    raw_request: dict,
    correlation_id: str,
) -> dict:
    """
    Extract and normalize fields from the raw request payload.
    Returns a clean, structured dict used by downstream agents.

    Returns:
        dict with extracted and normalized fields
    """
    logger.info("extract_fields_start", correlation_id=correlation_id,
                patient_id=patient_id)

    patient = get_patient(patient_id, correlation_id)

    extracted = {
        "patient_id": patient_id,
        "patient_name": patient.get("name") if patient else None,
        "insurance_id": patient.get("insurance_id") if patient else None,
        "request_type": request_type,
        "diagnosis_code": raw_request.get("diagnosis_code", ""),
        "procedure_code": raw_request.get("procedure_code", ""),
        "referring_provider": raw_request.get("referring_provider", ""),
        "requested_service": raw_request.get("requested_service", ""),
        "urgency_flag": raw_request.get("urgency_flag", False),
    }

    logger.info("extract_fields_complete", correlation_id=correlation_id,
                patient_id=patient_id, fields_extracted=list(extracted.keys()))
    return extracted


INTAKE_TOOLS = [validate_request, extract_fields]
