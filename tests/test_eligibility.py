"""
Tests for eligibility agent tools and validation logic.
"""

import pytest
from shared.validators import validate_eligibility_input


class TestValidateEligibilityInput:
    def test_valid_eligibility_input(self, post_intake_state):
        from shared.validators import validate_eligibility_input
        errors = validate_eligibility_input(post_intake_state)
        assert errors == []

    def test_intake_not_valid(self, post_intake_state):
        state = {**post_intake_state, "intake_status": "invalid"}
        errors = validate_eligibility_input(state)
        assert any("intake_status" in e for e in errors)

    def test_missing_extracted_fields(self, post_intake_state):
        state = {**post_intake_state, "extracted_fields": None}
        errors = validate_eligibility_input(state)
        assert any("extracted_fields" in e for e in errors)


class TestEligibilityTools:
    def test_check_eligibility_eligible_patient(self, correlation_id):
        from tools.eligibility_tools import check_eligibility
        result = check_eligibility.invoke({
            "patient_id": "P001",
            "correlation_id": correlation_id,
        })
        assert result["eligible"] is True
        assert "active coverage" in result["reason"]

    def test_check_eligibility_ineligible_patient(self, correlation_id):
        from tools.eligibility_tools import check_eligibility
        result = check_eligibility.invoke({
            "patient_id": "P003",
            "correlation_id": correlation_id,
        })
        assert result["eligible"] is False
        assert "expired" in result["reason"].lower() or "ineligible" in result["reason"].lower()

    def test_check_eligibility_patient_not_found(self, correlation_id):
        from tools.eligibility_tools import check_eligibility
        result = check_eligibility.invoke({
            "patient_id": "P999",
            "correlation_id": correlation_id,
        })
        assert result["eligible"] is False
        assert "No eligibility record" in result["reason"]

    def test_get_patient_record_returns_plan_type(self, correlation_id):
        from tools.eligibility_tools import get_patient_record
        result = get_patient_record.invoke({
            "patient_id": "P001",
            "correlation_id": correlation_id,
        })
        assert result.get("plan_type") == "PPO"
        assert result.get("eligible") is True

    def test_get_patient_record_not_found(self, correlation_id):
        from tools.eligibility_tools import get_patient_record
        result = get_patient_record.invoke({
            "patient_id": "P999",
            "correlation_id": correlation_id,
        })
        assert result == {}

    def test_p002_hmo_eligible(self, correlation_id):
        from tools.eligibility_tools import check_eligibility
        result = check_eligibility.invoke({
            "patient_id": "P002",
            "correlation_id": correlation_id,
        })
        assert result["eligible"] is True

    def test_p004_medicare_advantage_eligible(self, correlation_id):
        from tools.eligibility_tools import get_patient_record
        result = get_patient_record.invoke({
            "patient_id": "P004",
            "correlation_id": correlation_id,
        })
        assert result.get("plan_type") == "Medicare Advantage"
