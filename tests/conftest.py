"""
Shared pytest fixtures for the multi-agent healthcare workflow tests.
"""

import pytest
import uuid


@pytest.fixture
def correlation_id():
    return str(uuid.uuid4())


@pytest.fixture
def session_id():
    return str(uuid.uuid4())


@pytest.fixture
def valid_base_state(correlation_id, session_id):
    return {
        "patient_id": "P001",
        "request_type": "prior_authorization",
        "raw_request": {
            "diagnosis_code": "M54.5",
            "procedure_code": "97110",
            "referring_provider": "Dr. Smith",
            "requested_service": "Physical Therapy",
            "urgency_flag": False,
        },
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


@pytest.fixture
def post_intake_state(valid_base_state):
    return {
        **valid_base_state,
        "intake_status": "valid",
        "intake_errors": [],
        "extracted_fields": {
            "patient_id": "P001",
            "patient_name": "James Carter",
            "insurance_id": "INS-9921",
            "request_type": "prior_authorization",
            "diagnosis_code": "M54.5",
            "procedure_code": "97110",
            "referring_provider": "Dr. Smith",
            "requested_service": "Physical Therapy",
            "urgency_flag": False,
        },
        "workflow_status": "intake_complete",
        "next": "eligibility_agent",
    }


@pytest.fixture
def post_eligibility_state(post_intake_state):
    return {
        **post_intake_state,
        "eligibility_status": "eligible",
        "eligibility_details": {
            "patient_id": "P001",
            "plan_type": "PPO",
            "coverage_start": "2025-01-01",
            "coverage_end": "2025-12-31",
            "copay": 25.00,
            "eligible": True,
        },
        "workflow_status": "eligibility_complete",
        "next": "triage_agent",
    }


@pytest.fixture
def post_triage_state(post_eligibility_state):
    return {
        **post_eligibility_state,
        "priority": "high",
        "triage_reason": "Prior authorization required for PPO plan",
        "human_review_required": False,
        "workflow_status": "triage_complete",
        "next": "notifier_agent",
    }
