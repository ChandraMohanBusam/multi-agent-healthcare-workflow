"""
Tests for intake agent tools and validation logic.
Uses simulation mode (no real MySQL required).
"""

import pytest
from shared.validators import validate_intake_input, validate_patient_id, validate_request_type


class TestValidatePatientId:
    def test_valid_patient_id(self):
        assert validate_patient_id("P001") == []

    def test_missing_patient_id(self):
        errors = validate_patient_id(None)
        assert len(errors) == 1
        assert "required" in errors[0]

    def test_blank_patient_id(self):
        errors = validate_patient_id("   ")
        assert len(errors) == 1
        assert "blank" in errors[0]

    def test_patient_id_too_long(self):
        errors = validate_patient_id("P" * 51)
        assert len(errors) == 1
        assert "maximum length" in errors[0]


class TestValidateRequestType:
    def test_valid_request_types(self):
        for rtype in ["prior_authorization", "referral", "claim_review", "eligibility_check"]:
            assert validate_request_type(rtype) == []

    def test_invalid_request_type(self):
        errors = validate_request_type("invalid_type")
        assert len(errors) == 1
        assert "not valid" in errors[0]

    def test_missing_request_type(self):
        errors = validate_request_type(None)
        assert len(errors) == 1
        assert "required" in errors[0]


class TestValidateIntakeInput:
    def test_valid_intake_input(self, valid_base_state):
        errors = validate_intake_input(valid_base_state)
        assert errors == []

    def test_missing_patient_id(self, valid_base_state):
        state = {**valid_base_state, "patient_id": None}
        errors = validate_intake_input(state)
        assert any("patient_id" in e for e in errors)

    def test_missing_request_type(self, valid_base_state):
        state = {**valid_base_state, "request_type": None}
        errors = validate_intake_input(state)
        assert any("request_type" in e for e in errors)

    def test_missing_raw_request(self, valid_base_state):
        state = {**valid_base_state, "raw_request": None}
        errors = validate_intake_input(state)
        assert any("raw_request" in e for e in errors)

    def test_missing_correlation_id(self, valid_base_state):
        state = {**valid_base_state, "correlation_id": None}
        errors = validate_intake_input(state)
        assert any("correlation_id" in e for e in errors)


class TestIntakeTools:
    def test_validate_request_valid_patient(self, correlation_id):
        from tools.intake_tools import validate_request
        result = validate_request.invoke({
            "patient_id": "P001",
            "request_type": "prior_authorization",
            "raw_request": {"diagnosis_code": "M54.5"},
            "correlation_id": correlation_id,
        })
        assert result["valid"] is True
        assert result["errors"] == []

    def test_validate_request_patient_not_found(self, correlation_id):
        from tools.intake_tools import validate_request
        result = validate_request.invoke({
            "patient_id": "P005",
            "request_type": "prior_authorization",
            "raw_request": {"diagnosis_code": "M54.5"},
            "correlation_id": correlation_id,
        })
        assert result["valid"] is False
        assert len(result["errors"]) > 0

    def test_extract_fields_returns_expected_keys(self, correlation_id):
        from tools.intake_tools import extract_fields
        result = extract_fields.invoke({
            "patient_id": "P001",
            "request_type": "prior_authorization",
            "raw_request": {
                "diagnosis_code": "M54.5",
                "procedure_code": "97110",
                "urgency_flag": False,
            },
            "correlation_id": correlation_id,
        })
        assert "patient_id" in result
        assert "patient_name" in result
        assert "insurance_id" in result
        assert "request_type" in result
        assert "urgency_flag" in result

    def test_extract_fields_patient_name(self, correlation_id):
        from tools.intake_tools import extract_fields
        result = extract_fields.invoke({
            "patient_id": "P001",
            "request_type": "prior_authorization",
            "raw_request": {},
            "correlation_id": correlation_id,
        })
        assert result["patient_name"] == "James Carter"
