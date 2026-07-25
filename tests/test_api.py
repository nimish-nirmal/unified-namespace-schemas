# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Unit tests for the FastAPI REST API server."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from src.api.server import create_app, run_server
from src.engine.state_machine import AssetState, StateMachine
from src.engine.physics import PhysicsInstance


# ---------- Fixtures ----------


SAMPLE_PROFILE = {
    "baseline": {"ambient_temp_c": 22.0, "rpm": 1500},
    "thermal": {"target_operating_temp_c": 60.0, "heat_buildup_rate": 0.05, "cool_down_rate": 0.02},
    "operating_limits": {"warning_temp_c": 75.0, "max_temp_c": 85.0, "warning_vibration_mms": 4.5, "max_vibration_mms": 10.0},
    "sensors": [
        {"name": "temperature", "unit": "°C", "noise_std_dev": 0.5, "baseline": 22.0},
        {"name": "vibration", "unit": "mm/s", "noise_std_dev": 0.1, "baseline": 2.0},
    ],
}


@pytest.fixture
def asset_registry():
    """Create a minimal asset registry for testing."""
    sm = StateMachine(asset_id="PUMP-001", initial_state=AssetState.STOPPED, start_delay_seconds=0.1)
    physics = PhysicsInstance(SAMPLE_PROFILE)
    return {
        "PUMP-001": {
            "state_machine": sm,
            "physics": physics,
            "node": None,  # Not needed for API tests
        },
    }


@pytest.fixture
def client(asset_registry):
    app = create_app(asset_registry=asset_registry)
    return TestClient(app)


# ---------- Health Check Tests ----------


class TestHealthCheck:
    """Tests for the /health endpoint."""

    def test_health_returns_200(self, client):
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_returns_json(self, client):
        response = client.get("/health")
        data = response.json()
        assert data["status"] == "healthy"
        assert data["total_assets"] == 1
        assert "running_assets" in data
        assert "faulted_assets" in data

    def test_health_with_running_asset(self, client, asset_registry):
        """After starting an asset, running_assets should be 1."""
        import asyncio
        sm = asset_registry["PUMP-001"]["state_machine"]
        asyncio.get_event_loop().run_until_complete(
            sm.transition_to(AssetState.STARTING, trigger="auto_start")
        )
        asyncio.get_event_loop().run_until_complete(asyncio.sleep(0.2))

        response = client.get("/health")
        data = response.json()
        assert data["running_assets"] == 1


# ---------- List Assets Tests ----------


class TestListAssets:
    """Tests for the /api/v1/assets endpoint."""

    def test_list_assets_returns_200(self, client):
        response = client.get("/api/v1/assets")
        assert response.status_code == 200

    def test_list_assets_returns_assets(self, client):
        response = client.get("/api/v1/assets")
        data = response.json()
        assert "PUMP-001" in data
        assert data["PUMP-001"]["name"] == "PUMP-001"  # No node, so name falls back to asset_id

    def test_list_assets_contains_state_info(self, client):
        response = client.get("/api/v1/assets")
        data = response.json()
        assert "state" in data["PUMP-001"]
        assert data["PUMP-001"]["state"]["current_state"] == "STOPPED"

    def test_list_assets_contains_physics_info(self, client):
        response = client.get("/api/v1/assets")
        data = response.json()
        assert "physics" in data["PUMP-001"]
        assert "current_temp_c" in data["PUMP-001"]["physics"]


# ---------- State Transition Tests ----------


class TestStateTransition:
    """Tests for the POST /api/v1/assets/{asset_id}/state endpoint."""

    def test_valid_transition(self, client):
        response = client.post(
            "/api/v1/assets/PUMP-001/state",
            json={"target_state": "STARTING", "trigger": "manual"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["current_state"] == "STARTING"

    def test_invalid_transition(self, client):
        """STOPPED -> FAULT is not allowed."""
        response = client.post(
            "/api/v1/assets/PUMP-001/state",
            json={"target_state": "FAULT", "trigger": "manual"},
        )
        assert response.status_code == 409  # Conflict

    def test_transition_unknown_asset(self, client):
        response = client.post(
            "/api/v1/assets/UNKNOWN/state",
            json={"target_state": "RUNNING", "trigger": "manual"},
        )
        assert response.status_code == 404

    def test_transition_invalid_payload(self, client):
        response = client.post(
            "/api/v1/assets/PUMP-001/state",
            json={"target_state": "INVALID"},
        )
        assert response.status_code == 422  # Validation error


# ---------- Fault Injection Tests ----------


class TestFaultInjection:
    """Tests for the POST /api/v1/assets/{asset_id}/inject-fault endpoint."""

    def test_inject_fault_on_running_asset(self, client, asset_registry):
        """First start the asset, then inject a fault."""
        import asyncio
        sm = asset_registry["PUMP-001"]["state_machine"]
        asyncio.get_event_loop().run_until_complete(
            sm.transition_to(AssetState.STARTING, trigger="auto_start")
        )
        asyncio.get_event_loop().run_until_complete(asyncio.sleep(0.2))

        response = client.post(
            "/api/v1/assets/PUMP-001/inject-fault",
            json={"fault_type": "overheat", "fault_code": "OVERHEAT_001"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["state_transitioned"] is True
        assert data["current_state"] == "FAULT"

    def test_inject_fault_on_stopped_asset_fails(self, client):
        """Cannot inject fault on a stopped asset."""
        response = client.post(
            "/api/v1/assets/PUMP-001/inject-fault",
            json={"fault_type": "overheat", "fault_code": "OVERHEAT_001"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["state_transitioned"] is False  # State machine rejected it

    def test_inject_fault_unknown_asset(self, client):
        response = client.post(
            "/api/v1/assets/UNKNOWN/inject-fault",
            json={"fault_type": "overheat", "fault_code": "OVERHEAT_001"},
        )
        assert response.status_code == 404


# ---------- run_server Tests ----------


class TestRunServer:
    """Tests for the run_server function."""

    def test_run_server_default_host(self):
        """run_server should default to 127.0.0.1 (not 0.0.0.0)."""
        import inspect
        sig = inspect.signature(run_server)
        assert sig.parameters["host"].default == "127.0.0.1"

    def test_run_server_default_port(self):
        import inspect
        sig = inspect.signature(run_server)
        assert sig.parameters["port"].default == 8000