# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Unit tests for the JSON schema validator."""

from __future__ import annotations

from datetime import datetime, timezone
import pytest
from src.formatters.validator import SchemaValidator


# ---------- Fixtures ----------


@pytest.fixture
def validator():
    return SchemaValidator()


# ---------- Schema Loading Tests ----------


class TestSchemaValidatorInit:
    """Tests for SchemaValidator initialization."""

    def test_all_schemas_loaded(self, validator):
        """All 5 schemas should be loaded by default."""
        loaded = validator.get_loaded_schemas()
        assert sorted(loaded) == sorted(["asset", "state", "edge", "alert", "legacy"])


# ---------- State Schema Validation ----------


class TestStateValidation:
    """Tests for state payload validation."""

    def test_valid_state_payload(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "current_state": "RUNNING",
            "previous_state": "STARTING",
            "transition_trigger": "auto_start_complete",
        }
        errors = validator.validate_payload("state", payload)
        assert errors == []

    def test_state_missing_required_field(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "current_state": "RUNNING",
            # missing previous_state and transition_trigger
        }
        errors = validator.validate_payload("state", payload)
        assert len(errors) > 0

    def test_state_invalid_enum_value(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "current_state": "INVALID_STATE",
            "previous_state": "STOPPED",
            "transition_trigger": "manual",
        }
        errors = validator.validate_payload("state", payload)
        assert len(errors) > 0

    def test_state_additional_properties_rejected(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "current_state": "RUNNING",
            "previous_state": "STOPPED",
            "transition_trigger": "manual",
            "extra_field": "should_not_exist",
        }
        errors = validator.validate_payload("state", payload)
        assert len(errors) > 0

    def test_state_invalid_timestamp_format(self, validator):
        """Format validation is opt-in in Draft 2020-12; this test documents
        that 'not-a-timestamp' passes format validation by default."""
        payload = {
            "timestamp": "not-a-timestamp",
            "asset_id": "PUMP-001",
            "current_state": "RUNNING",
            "previous_state": "STOPPED",
            "transition_trigger": "manual",
        }
        errors = validator.validate_payload("state", payload)
        # Draft 2020-12 does not enforce format by default
        assert errors == []


# ---------- Edge Schema Validation ----------


class TestEdgeValidation:
    """Tests for edge telemetry payload validation."""

    def test_valid_edge_payload(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "name": "temperature",
            "value": 60.5,
            "unit": "°C",
            "quality": "GOOD",
        }
        errors = validator.validate_payload("edge", payload)
        assert errors == []

    def test_edge_missing_required_field(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "name": "temperature",
            "value": 60.5,
            # missing unit and quality
        }
        errors = validator.validate_payload("edge", payload)
        assert len(errors) > 0

    def test_edge_invalid_quality(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "name": "temperature",
            "value": 60.5,
            "unit": "°C",
            "quality": "INVALID",
        }
        errors = validator.validate_payload("edge", payload)
        assert len(errors) > 0

    def test_edge_with_metadata(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "name": "temperature",
            "value": 60.5,
            "unit": "°C",
            "quality": "GOOD",
            "metadata": {
                "asset_id": "PUMP-001",
                "sensor_id": "PUMP-001/temperature",
                "fault_active": False,
            },
        }
        errors = validator.validate_payload("edge", payload)
        assert errors == []

    def test_edge_additional_properties_rejected(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "name": "temperature",
            "value": 60.5,
            "unit": "°C",
            "quality": "GOOD",
            "extra_field": "not_allowed",
        }
        errors = validator.validate_payload("edge", payload)
        assert len(errors) > 0


# ---------- Asset (Birth Certificate) Schema Validation ----------


class TestAssetValidation:
    """Tests for asset birth certificate payload validation."""

    def test_valid_asset_payload(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "name": "Main Pump",
            "asset_type": "CentrifugalPump",
            "manufacturer": "Grundfos",
            "model": "CR-45",
            "location": "Building A",
        }
        errors = validator.validate_payload("asset", payload)
        assert errors == []

    def test_asset_missing_required_field(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "name": "Main Pump",
            # missing asset_type, manufacturer, model, location
        }
        errors = validator.validate_payload("asset", payload)
        assert len(errors) > 0

    def test_asset_with_optional_fields(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "name": "Main Pump",
            "asset_type": "CentrifugalPump",
            "manufacturer": "Grundfos",
            "model": "CR-45",
            "location": "Building A",
            "profile": "centrifugal_pump",
            "publish_interval_ms": 1000,
            "metadata": {"power_rating_kw": 45},
        }
        errors = validator.validate_payload("asset", payload)
        assert errors == []

    def test_asset_invalid_publish_interval(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "name": "Main Pump",
            "asset_type": "CentrifugalPump",
            "manufacturer": "Grundfos",
            "model": "CR-45",
            "location": "Building A",
            "publish_interval_ms": 50,  # below minimum of 100
        }
        errors = validator.validate_payload("asset", payload)
        assert len(errors) > 0


# ---------- Alert Schema Validation ----------


class TestAlertValidation:
    """Tests for alert payload validation."""

    def test_valid_alert_payload(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "severity": 3,
            "alarm_code": "OVERHEAT_001",
            "message": "Temperature exceeded warning threshold",
        }
        errors = validator.validate_payload("alert", payload)
        assert errors == []

    def test_alert_missing_required_field(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "severity": 3,
            # missing alarm_code and message
        }
        errors = validator.validate_payload("alert", payload)
        assert len(errors) > 0

    def test_alert_invalid_severity_range(self, validator):
        """Severity must be between 1 and 5."""
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "severity": 10,
            "alarm_code": "OVERHEAT_001",
            "message": "Severity out of range",
        }
        errors = validator.validate_payload("alert", payload)
        assert len(errors) > 0

    def test_alert_severity_below_minimum(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "severity": 0,
            "alarm_code": "OVERHEAT_001",
            "message": "Severity below minimum",
        }
        errors = validator.validate_payload("alert", payload)
        assert len(errors) > 0

    def test_alert_with_thresholds(self, validator):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "severity": 5,
            "alarm_code": "OVERHEAT_CRITICAL",
            "message": "Critical overheat detected",
            "threshold_upper": 85.0,
            "current_value": 87.3,
        }
        errors = validator.validate_payload("alert", payload)
        assert errors == []


# ---------- Cross-Schema Tests ----------


class TestCrossSchema:
    """Tests that span multiple schemas."""

    def test_is_valid_method(self, validator):
        valid = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "asset_id": "PUMP-001",
            "current_state": "RUNNING",
            "previous_state": "STARTING",
            "transition_trigger": "auto_start_complete",
        }
        invalid = {"bad": "payload"}
        assert validator.is_valid("state", valid) is True
        assert validator.is_valid("state", invalid) is False

    def test_unknown_schema_name(self, validator):
        errors = validator.validate_payload("nonexistent_schema", {})
        assert len(errors) == 1
        assert "not loaded" in errors[0]