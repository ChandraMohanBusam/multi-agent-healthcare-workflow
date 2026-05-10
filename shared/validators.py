"""
Input validators for all agents in the healthcare workflow.
Validates incoming state fields before any agent begins processing.
Fail-fast: returns errors immediately rather than propagating bad data.
"""

from typing import Optional


VALID_REQUEST_TYPES = {
    "prior_authorization",
    "referral",
    "claim_review",
    "eligibility_check",
}


def validate_patient_id(patient_id: Optional[str]) -> list[str]:
    errors = []
    if not patient_id:
        errors.append("patient_id is required")
    elif not isinstance(patient_id, str):
        errors.append("patient_id must be a string")
    elif len(patient_id.strip()) == 0:
        errors.append("patient_id cannot be blank")
    elif len(patient_id) > 50:
        errors.append("patient_id exceeds maximum length of 50 characters")
    return errors


def validate_request_type(request_type: Optional[str]) -> list[str]:
    errors = []
    if not request_type:
        errors.append("request_type is required")
    elif request_type not in VALID_REQUEST_TYPES:
        errors.append(
            f"request_type '{request_type}' is not valid. "
            f"Must be one of: {', '.join(sorted(VALID_REQUEST_TYPES))}"
        )
    return errors


def validate_raw_request(raw_request: Optional[dict]) -> list[str]:
    errors = []
    if not raw_request:
        errors.append("raw_request payload is required")
    elif not isinstance(raw_request, dict):
        errors.append("raw_request must be a dictionary")
    return errors


def validate_correlation_id(correlation_id: Optional[str]) -> list[str]:
    errors = []
    if not correlation_id:
        errors.append("correlation_id is required")
    return errors


def validate_intake_input(state: dict) -> list[str]:
    """Full validation for intake agent entry point."""
    errors = []
    errors.extend(validate_patient_id(state.get("patient_id")))
    errors.extend(validate_request_type(state.get("request_type")))
    errors.extend(validate_raw_request(state.get("raw_request")))
    errors.extend(validate_correlation_id(state.get("correlation_id")))
    return errors


def validate_eligibility_input(state: dict) -> list[str]:
    """Validates that intake completed successfully before eligibility runs."""
    errors = []
    errors.extend(validate_patient_id(state.get("patient_id")))
    if state.get("intake_status") != "valid":
        errors.append("intake_status must be 'valid' before eligibility check")
    if not state.get("extracted_fields"):
        errors.append("extracted_fields from intake agent are required")
    return errors


def validate_triage_input(state: dict) -> list[str]:
    """Validates that eligibility completed before triage runs."""
    errors = []
    errors.extend(validate_patient_id(state.get("patient_id")))
    if state.get("eligibility_status") not in ("eligible", "ineligible"):
        errors.append("eligibility_status must be resolved before triage")
    return errors


def validate_notifier_input(state: dict) -> list[str]:
    """Validates that triage completed before notification runs."""
    errors = []
    errors.extend(validate_patient_id(state.get("patient_id")))
    if not state.get("priority"):
        errors.append("priority from triage agent is required before notification")
    if state.get("workflow_status") not in (
        "triage_complete", "awaiting_human_review"
    ):
        errors.append("workflow must reach triage_complete before notification")
    return errors
