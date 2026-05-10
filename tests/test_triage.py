"""
Tests for triage agent tools and validation logic.
"""

import pytest
from shared.validators import validate_triage_input


class TestValidateTriageInput:
    def test_valid_triage_input(self, post_eligibility_state):
        errors = validate_triage_input(post_eligibility_state)
        assert errors == []

    def test_missing_eligibility_status(self, post_eligibility_state):
        state = {**post_eligibility_state, "eligibility_status": None}
        errors = validate_triage_input(state)
        assert any("eligibility_status" in e for e in errors)

    def test_eligibility_in_error_state(self, post_eligibility_state):
        state = {**post_eligibility_state, "eligibility_status": "error"}
        errors = validate_triage_input(state)
        assert any("eligibility_status" in e for e in errors)


class TestTriageTools:
    def test_assess_priority_high_ppo_prior_auth(self, correlation_id):
        from tools.triage_tools import assess_priority
        result = assess_priority.invoke({
            "patient_id": "P001",
            "request_type": "prior_authorization",
            "eligibility_details": {"plan_type": "PPO"},
            "urgency_flag": False,
            "correlation_id": correlation_id,
        })
        assert result["priority"] == "high"
        assert result["human_review_required"] is False

    def test_assess_priority_low_referral(self, correlation_id):
        from tools.triage_tools import assess_priority
        result = assess_priority.invoke({
            "patient_id": "P002",
            "request_type": "referral",
            "eligibility_details": {"plan_type": "HMO"},
            "urgency_flag": False,
            "correlation_id": correlation_id,
        })
        assert result["priority"] == "low"

    def test_assess_priority_urgency_overrides(self, correlation_id):
        from tools.triage_tools import assess_priority
        result = assess_priority.invoke({
            "patient_id": "P002",
            "request_type": "referral",
            "eligibility_details": {"plan_type": "HMO"},
            "urgency_flag": True,
            "correlation_id": correlation_id,
        })
        assert result["priority"] == "high"
        assert "Urgency" in result["reason"]

    def test_assess_priority_human_review_required(self, correlation_id):
        from tools.triage_tools import assess_priority
        result = assess_priority.invoke({
            "patient_id": "P004",
            "request_type": "prior_authorization",
            "eligibility_details": {"plan_type": "Medicare Advantage"},
            "urgency_flag": True,
            "correlation_id": correlation_id,
        })
        assert result["human_review_required"] is True
        assert "human review" in result["reason"].lower()

    def test_get_queue_status_found(self, correlation_id):
        from tools.triage_tools import get_queue_status
        result = get_queue_status.invoke({
            "patient_id": "P001",
            "correlation_id": correlation_id,
        })
        assert result.get("queue_id") == "Q-10041"
        assert result.get("status") == "pending"

    def test_get_queue_status_not_found(self, correlation_id):
        from tools.triage_tools import get_queue_status
        result = get_queue_status.invoke({
            "patient_id": "P999",
            "correlation_id": correlation_id,
        })
        assert result == {}

    def test_update_priority_in_queue(self, correlation_id):
        from tools.triage_tools import update_priority_in_queue
        result = update_priority_in_queue.invoke({
            "patient_id": "P001",
            "priority": "high",
            "correlation_id": correlation_id,
        })
        assert result["success"] is True

    def test_update_priority_patient_not_found(self, correlation_id):
        from tools.triage_tools import update_priority_in_queue
        result = update_priority_in_queue.invoke({
            "patient_id": "P999",
            "priority": "high",
            "correlation_id": correlation_id,
        })
        assert result["success"] is False
