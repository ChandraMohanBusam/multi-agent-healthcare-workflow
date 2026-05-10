"""
Main entry point for the multi-agent healthcare workflow.

Usage:
    python main.py

Runs all five simulation scenarios covering every workflow branch:
  P001 - Happy path, high priority, prior_authorization
  P002 - Happy path, low priority, referral
  P003 - Ineligible patient, eligibility rejection path
  P004 - Human-in-the-loop review required
  P005 - Patient not found, intake failure path
"""

from agents.supervisor import run_workflow


def print_result(scenario: str, result: dict):
    print(f"\n{'=' * 60}")
    print(f"SCENARIO: {scenario}")
    print(f"{'=' * 60}")
    print(f"  patient_id        : {result.get('patient_id')}")
    print(f"  workflow_status   : {result.get('workflow_status')}")
    print(f"  intake_status     : {result.get('intake_status')}")
    print(f"  eligibility_status: {result.get('eligibility_status')}")
    print(f"  priority          : {result.get('priority')}")
    print(f"  human_review      : {result.get('human_review_required')}")
    print(f"  notification      : {result.get('notification_status')}")
    print(f"  audit_logged      : {result.get('audit_logged')}")
    if result.get("error_message"):
        print(f"  error_message     : {result.get('error_message')}")
    print(f"  correlation_id    : {result.get('correlation_id')}")


if __name__ == "__main__":

    # Scenario 1: Happy path, high priority
    result = run_workflow(
        patient_id="P001",
        request_type="prior_authorization",
        raw_request={
            "diagnosis_code": "M54.5",
            "procedure_code": "97110",
            "referring_provider": "Dr. Smith",
            "requested_service": "Physical Therapy",
            "urgency_flag": False,
        },
    )
    print_result("P001 - Happy path, high priority prior_authorization", result)

    # Scenario 2: Happy path, low priority referral
    result = run_workflow(
        patient_id="P002",
        request_type="referral",
        raw_request={
            "diagnosis_code": "J06.9",
            "procedure_code": "99213",
            "referring_provider": "Dr. Lee",
            "requested_service": "ENT Specialist",
            "urgency_flag": False,
        },
    )
    print_result("P002 - Happy path, low priority referral", result)

    # Scenario 3: Ineligible patient
    result = run_workflow(
        patient_id="P003",
        request_type="prior_authorization",
        raw_request={
            "diagnosis_code": "E11.9",
            "procedure_code": "99214",
            "referring_provider": "Dr. Patel",
            "requested_service": "Endocrinology Consult",
            "urgency_flag": False,
        },
    )
    print_result("P003 - Ineligible patient (expired coverage)", result)

    # Scenario 4: Human review required (HITL interrupt fires here)
    result = run_workflow(
        patient_id="P004",
        request_type="prior_authorization",
        raw_request={
            "diagnosis_code": "I10",
            "procedure_code": "93000",
            "referring_provider": "Dr. Johnson",
            "requested_service": "Cardiac Monitoring",
            "urgency_flag": True,
        },
    )
    print_result("P004 - Human-in-the-loop review required", result)

    # Scenario 5: Patient not found
    result = run_workflow(
        patient_id="P005",
        request_type="prior_authorization",
        raw_request={
            "diagnosis_code": "R05",
            "procedure_code": "71046",
            "referring_provider": "Dr. Adams",
            "requested_service": "Chest X-Ray",
            "urgency_flag": False,
        },
    )
    print_result("P005 - Patient not found, intake failure", result)
