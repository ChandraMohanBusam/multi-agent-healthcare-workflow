"""
Shared AgentState definition for the multi-agent healthcare workflow.
All agents read from and write to this state. The supervisor uses it
to make routing decisions via conditional edges.
"""

from typing import TypedDict, Optional, Literal


class AgentState(TypedDict):
    """
    Shared state passed between all agents in the workflow.
    Each agent reads what it needs and writes its results back.
    The supervisor reads 'next' and 'workflow_status' to decide routing.
    """

    # --- Input ---
    patient_id: str
    request_type: str                  # e.g. "prior_authorization", "referral"
    raw_request: dict                  # original incoming request payload
    correlation_id: str                # unique ID for structured logging and tracing
    session_id: str                    # Redis session key

    # --- Intake Agent output ---
    intake_status: Optional[Literal["valid", "invalid"]]
    intake_errors: Optional[list[str]]
    extracted_fields: Optional[dict]   # cleaned and validated fields from raw_request

    # --- Eligibility Agent output ---
    eligibility_status: Optional[Literal["eligible", "ineligible", "error"]]
    eligibility_details: Optional[dict]  # plan_type, copay, coverage dates

    # --- Triage Agent output ---
    priority: Optional[Literal["high", "medium", "low"]]
    triage_reason: Optional[str]
    human_review_required: Optional[bool]
    human_review_decision: Optional[Literal["approved", "rejected", "escalated"]]

    # --- Notifier Agent output ---
    notification_status: Optional[Literal["sent", "failed"]]
    notification_channel: Optional[str]
    audit_logged: Optional[bool]

    # --- Supervisor routing ---
    next: Optional[str]                # which agent to call next
    workflow_status: Optional[Literal[
        "started",
        "intake_complete",
        "eligibility_complete",
        "triage_complete",
        "awaiting_human_review",
        "completed",
        "failed",
        "rolled_back"
    ]]
    error_message: Optional[str]       # populated on any agent failure
    retry_count: Optional[int]         # tracks retries before rollback
