"""
Tests for notifier agent tools and validation logic.
"""

import pytest
from shared.validators import validate_notifier_input


class TestValidateNotifierInput:
    def test_valid_notifier_input(self, post_triage_state):
        errors = validate_notifier_input(post_triage_state)
        assert errors == []

    def test_missing_priority(self, post_triage_state):
        state = {**post_triage_state, "priority": None}
        errors = validate_notifier_input(state)
        assert any("priority" in e for e in errors)

    def test_wrong_workflow_status(self, post_triage_state):
        state = {**post_triage_state, "workflow_status": "started"}
        errors = validate_notifier_input(state)
        assert any("triage_complete" in e for e in errors)


class TestNotifierTools:
    def test_send_notification_log_channel(self, post_triage_state, correlation_id):
        from tools.notifier_tools import send_notification
        result = send_notification.invoke({
            "patient_id": "P001",
            "patient_name": "James Carter",
            "request_type": "prior_authorization",
            "priority": "high",
            "eligibility_status": "eligible",
            "workflow_status": "completed",
            "human_review_decision": "N/A",
            "correlation_id": correlation_id,
        })
        assert result["success"] is True
        assert result["channel"] == "log"

    def test_log_audit_returns_logged_true(self, post_triage_state, correlation_id, session_id):
        from tools.notifier_tools import log_audit
        result = log_audit.invoke({
            "patient_id": "P001",
            "correlation_id": correlation_id,
            "workflow_status": "completed",
            "priority": "high",
            "eligibility_status": "eligible",
            "human_review_decision": "N/A",
            "session_id": session_id,
        })
        assert result["logged"] is True
        assert "timestamp" in result

    def test_log_audit_timestamp_format(self, correlation_id, session_id):
        from tools.notifier_tools import log_audit
        result = log_audit.invoke({
            "patient_id": "P002",
            "correlation_id": correlation_id,
            "workflow_status": "completed",
            "priority": "low",
            "eligibility_status": "eligible",
            "human_review_decision": "N/A",
            "session_id": session_id,
        })
        assert "T" in result["timestamp"]  # ISO 8601 format check
        assert "Z" in result["timestamp"] or "+" in result["timestamp"]
