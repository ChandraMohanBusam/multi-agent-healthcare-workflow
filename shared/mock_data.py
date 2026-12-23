"""
Simulation mock data for the healthcare workflow.
Used when agent_config.json database.mode = "simulation".

Each record covers a specific scenario so every conditional edge
and every workflow branch gets exercised during testing.

Scenarios covered:
  P001 - eligible patient, prior_authorization, high priority    -> full happy path
  P002 - eligible patient, referral, low priority                -> happy path, low priority
  P003 - ineligible patient, prior_authorization                 -> eligibility rejection path
  P004 - eligible patient, prior_authorization, high priority    -> human-in-loop review path
  P005 - patient record missing                                  -> intake failure path
"""

# --- Patients ---

MOCK_PATIENTS = {
    "P001": {
        "patient_id": "P001",
        "name": "James Carter",
        "dob": "1978-04-12",
        "insurance_id": "INS-9921",
        "status": "active",
    },
    "P002": {
        "patient_id": "P002",
        "name": "Maria Santos",
        "dob": "1965-09-30",
        "insurance_id": "INS-4437",
        "status": "active",
    },
    "P003": {
        "patient_id": "P003",
        "name": "David Nguyen",
        "dob": "1990-01-15",
        "insurance_id": "INS-7723",
        "status": "active",
    },
    "P004": {
        "patient_id": "P004",
        "name": "Angela Brooks",
        "dob": "1955-07-22",
        "insurance_id": "INS-3381",
        "status": "active",
    },
    # P005 intentionally missing to exercise patient-not-found path
}

# --- Eligibility ---

MOCK_ELIGIBILITY = {
    "P001": {
        "patient_id": "P001",
        "plan_type": "PPO",
        "coverage_start": "2025-01-01",
        "coverage_end": "2035-12-31",
        "copay": 25.00,
        "eligible": True,
    },
    "P002": {
        "patient_id": "P002",
        "plan_type": "HMO",
        "coverage_start": "2025-01-01",
        "coverage_end": "2035-12-31",
        "copay": 15.00,
        "eligible": True,
    },
    "P003": {
        "patient_id": "P003",
        "plan_type": "PPO",
        "coverage_start": "2024-01-01",
        "coverage_end": "2024-12-31",   # expired coverage
        "copay": 30.00,
        "eligible": False,
    },
    "P004": {
        "patient_id": "P004",
        "plan_type": "Medicare Advantage",
        "coverage_start": "2025-01-01",
        "coverage_end": "2035-12-31",
        "copay": 0.00,
        "eligible": True,
    },
}

# --- Workflow Queue ---

MOCK_QUEUE = {
    "P001": {
        "queue_id": "Q-10041",
        "patient_id": "P001",
        "request_type": "prior_authorization",
        "priority": None,
        "status": "pending",
        "created_at": "2025-05-09T08:30:00",
    },
    "P002": {
        "queue_id": "Q-10042",
        "patient_id": "P002",
        "request_type": "referral",
        "priority": None,
        "status": "pending",
        "created_at": "2025-05-09T09:00:00",
    },
    "P003": {
        "queue_id": "Q-10043",
        "patient_id": "P003",
        "request_type": "prior_authorization",
        "priority": None,
        "status": "pending",
        "created_at": "2025-05-09T09:15:00",
    },
    "P004": {
        "queue_id": "Q-10044",
        "patient_id": "P004",
        "request_type": "prior_authorization",
        "priority": None,
        "status": "pending",
        "created_at": "2025-05-09T09:30:00",
    },
}

# --- Triage rules (used by triage tools in simulation mode) ---

# Determines high priority based on request type and plan
HIGH_PRIORITY_CONDITIONS = {
    ("prior_authorization", "Medicare Advantage"),
    ("prior_authorization", "PPO"),
}

# Patients requiring mandatory human review (e.g. complex cases)
HUMAN_REVIEW_REQUIRED_PATIENTS = {"P004"}
