"""
Tests for supervisor routing functions and health check / rollback nodes.
These tests verify conditional edge logic without invoking LLM calls.
"""

import pytest
from agents.supervisor import (
    route_after_intake,
    route_after_eligibility,
    route_after_triage,
    route_after_health_check,
    health_check_node,
    rollback_node,
)


class TestRouteAfterIntake:
    def test_routes_to_eligibility_on_valid(self, post_intake_state):
        result = route_after_intake(post_intake_state)
        assert result == "eligibility_agent"

    def test_routes_to_rollback_on_invalid(self, valid_base_state):
        state = {**valid_base_state, "next": "rollback", "intake_status": "invalid"}
        result = route_after_intake(state)
        assert result == "rollback"

    def test_defaults_to_rollback_on_missing_next(self, valid_base_state):
        state = {**valid_base_state, "next": None}
        result = route_after_intake(state)
        assert result == "rollback"


class TestRouteAfterEligibility:
    def test_routes_to_triage_when_eligible(self, post_eligibility_state):
        result = route_after_eligibility(post_eligibility_state)
        assert result == "triage_agent"

    def test_routes_to_notifier_when_ineligible(self, post_intake_state):
        state = {
            **post_intake_state,
            "eligibility_status": "ineligible",
            "next": "notifier_agent",
        }
        result = route_after_eligibility(state)
        assert result == "notifier_agent"

    def test_routes_to_rollback_on_error(self, post_intake_state):
        state = {
            **post_intake_state,
            "eligibility_status": "error",
            "next": "rollback",
        }
        result = route_after_eligibility(state)
        assert result == "rollback"


class TestRouteAfterTriage:
    def test_always_routes_to_health_check(self, post_triage_state):
        result = route_after_triage(post_triage_state)
        assert result == "health_check"


class TestHealthCheckNode:
    def test_passes_with_complete_state(self, post_triage_state):
        result = health_check_node(post_triage_state)
        assert result.get("next") == "notifier_agent"

    def test_fails_missing_intake_status(self, post_triage_state):
        state = {**post_triage_state, "intake_status": None}
        result = health_check_node(state)
        assert result.get("next") == "rollback"
        assert result.get("workflow_status") == "failed"

    def test_fails_missing_priority_for_eligible(self, post_triage_state):
        state = {**post_triage_state, "priority": None}
        result = health_check_node(state)
        assert result.get("next") == "rollback"

    def test_fails_missing_extracted_fields(self, post_triage_state):
        state = {**post_triage_state, "extracted_fields": None}
        result = health_check_node(state)
        assert result.get("next") == "rollback"

    def test_passes_ineligible_without_priority(self, post_intake_state):
        state = {
            **post_intake_state,
            "eligibility_status": "ineligible",
            "eligibility_details": {},
            "priority": None,
            "workflow_status": "triage_complete",
        }
        result = health_check_node(state)
        assert result.get("next") == "notifier_agent"


class TestRollbackNode:
    def test_sets_rolled_back_status(self, valid_base_state):
        state = {
            **valid_base_state,
            "error_message": "Test error",
            "workflow_status": "failed",
        }
        result = rollback_node(state)
        assert result.get("workflow_status") == "rolled_back"
