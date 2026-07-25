# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Unit tests for the asset state machine."""

from __future__ import annotations

import asyncio
import pytest
from src.engine.state_machine import AssetState, StateMachine, ALLOWED_TRANSITIONS


class TestAssetState:
    """Tests for the AssetState enum."""

    def test_enum_values(self):
        assert AssetState.STOPPED.value == "STOPPED"
        assert AssetState.STARTING.value == "STARTING"
        assert AssetState.RUNNING.value == "RUNNING"
        assert AssetState.FAULT.value == "FAULT"
        assert AssetState.MAINTENANCE.value == "MAINTENANCE"

    def test_enum_members(self):
        assert len(AssetState) == 5


class TestAllowedTransitions:
    """Tests for the ALLOWED_TRANSITIONS mapping."""

    def test_stopped_transitions(self):
        assert ALLOWED_TRANSITIONS[AssetState.STOPPED] == {
            AssetState.STARTING, AssetState.MAINTENANCE,
        }

    def test_starting_transitions(self):
        assert ALLOWED_TRANSITIONS[AssetState.STARTING] == {
            AssetState.RUNNING, AssetState.FAULT, AssetState.STOPPED,
        }

    def test_running_transitions(self):
        assert ALLOWED_TRANSITIONS[AssetState.RUNNING] == {
            AssetState.FAULT, AssetState.STOPPED, AssetState.MAINTENANCE,
        }

    def test_fault_transitions(self):
        assert ALLOWED_TRANSITIONS[AssetState.FAULT] == {
            AssetState.STOPPED, AssetState.MAINTENANCE,
        }

    def test_maintenance_transitions(self):
        assert ALLOWED_TRANSITIONS[AssetState.MAINTENANCE] == {
            AssetState.STOPPED,
        }


class TestStateMachine:
    """Tests for the StateMachine class."""

    @pytest.fixture
    def sm(self):
        return StateMachine(
            asset_id="PUMP-001",
            initial_state=AssetState.STOPPED,
            start_delay_seconds=0.1,
        )

    @pytest.mark.asyncio
    async def test_initial_state(self, sm):
        assert sm.asset_id == "PUMP-001"
        assert sm.state == AssetState.STOPPED
        assert sm.previous_state == AssetState.STOPPED

    @pytest.mark.asyncio
    async def test_valid_transition(self, sm):
        result = await sm.transition_to(AssetState.STARTING, trigger="manual")
        assert result is True
        assert sm.state == AssetState.STARTING
        assert sm.previous_state == AssetState.STOPPED

    @pytest.mark.asyncio
    async def test_invalid_transition(self, sm):
        """STOPPED -> FAULT is not allowed."""
        result = await sm.transition_to(AssetState.FAULT, trigger="manual")
        assert result is False
        assert sm.state == AssetState.STOPPED

    @pytest.mark.asyncio
    async def test_transition_to_running(self, sm):
        await sm.transition_to(AssetState.STARTING, trigger="manual")
        await sm.transition_to(AssetState.RUNNING, trigger="manual")
        assert sm.state == AssetState.RUNNING

    @pytest.mark.asyncio
    async def test_auto_start_delay(self, sm):
        """STARTING should auto-transition to RUNNING after delay."""
        await sm.transition_to(AssetState.STARTING, trigger="auto_start")
        assert sm.state == AssetState.STARTING
        await asyncio.sleep(0.2)
        assert sm.state == AssetState.RUNNING

    @pytest.mark.asyncio
    async def test_inject_fault_from_running(self, sm):
        await sm.transition_to(AssetState.STARTING, trigger="auto_start")
        await asyncio.sleep(0.2)
        assert sm.state == AssetState.RUNNING
        result = await sm.inject_fault(fault_code="OVERHEAT_001")
        assert result is True
        assert sm.state == AssetState.FAULT

    @pytest.mark.asyncio
    async def test_inject_fault_from_stopped_fails(self, sm):
        """Cannot inject fault from STOPPED state."""
        result = await sm.inject_fault()
        assert result is False
        assert sm.state == AssetState.STOPPED

    @pytest.mark.asyncio
    async def test_reset_to_stopped(self, sm):
        await sm.transition_to(AssetState.STARTING, trigger="auto_start")
        await asyncio.sleep(0.2)
        await sm.inject_fault()
        assert sm.state == AssetState.FAULT
        result = await sm.reset_to_stopped()
        assert result is True
        assert sm.state == AssetState.STOPPED

    @pytest.mark.asyncio
    async def test_get_state_info(self, sm):
        info = sm.get_state_info()
        assert info["asset_id"] == "PUMP-001"
        assert info["current_state"] == "STOPPED"
        assert info["previous_state"] == "STOPPED"

    @pytest.mark.asyncio
    async def test_on_transition_callback(self):
        """The on_transition callback should be invoked on state change."""
        call_log = []

        def callback(asset_id, old_state, new_state, trigger):
            call_log.append((asset_id, old_state, new_state, trigger))

        sm = StateMachine(
            asset_id="PUMP-001",
            initial_state=AssetState.STOPPED,
            start_delay_seconds=0.1,
            on_transition=callback,
        )
        await sm.transition_to(AssetState.STARTING, trigger="manual")
        assert len(call_log) == 1
        assert call_log[0] == ("PUMP-001", AssetState.STOPPED, AssetState.STARTING, "manual")

    @pytest.mark.asyncio
    async def test_on_transition_called_on_auto_start(self, sm):
        """The callback should also fire for auto-start transitions."""
        call_log = []

        def callback(asset_id, old_state, new_state, trigger):
            call_log.append((asset_id, old_state, new_state, trigger))

        sm = StateMachine(
            asset_id="PUMP-001",
            initial_state=AssetState.STOPPED,
            start_delay_seconds=0.1,
            on_transition=callback,
        )
        await sm.transition_to(AssetState.STARTING, trigger="auto_start")
        await asyncio.sleep(0.2)
        # Should have: STOPPED->STARTING (manual) and STARTING->RUNNING (auto_start_complete)
        assert len(call_log) == 2
        assert call_log[1][2] == AssetState.RUNNING
        assert call_log[1][3] == "auto_start_complete"

    @pytest.mark.asyncio
    async def test_concurrent_transitions_are_thread_safe(self, sm):
        """Multiple concurrent transition attempts should be safe."""
        async def try_transition(target):
            return await sm.transition_to(target, trigger="concurrent")

        results = await asyncio.gather(
            try_transition(AssetState.STARTING),
            try_transition(AssetState.MAINTENANCE),
        )
        # Only one should succeed (STARTING is valid, MAINTENANCE is also valid from STOPPED)
        # But due to the lock, only the first one will take effect
        assert any(results)  # At least one succeeded
        assert sm.state in (AssetState.STARTING, AssetState.MAINTENANCE)

    @pytest.mark.asyncio
    async def test_cancel_auto_start_on_manual_transition(self, sm):
        """A manual transition should cancel pending auto-start."""
        await sm.transition_to(AssetState.STARTING, trigger="auto_start")
        assert sm.state == AssetState.STARTING
        # Manually transition to STOPPED before auto-start fires
        await sm.transition_to(AssetState.STOPPED, trigger="manual")
        assert sm.state == AssetState.STOPPED
        # Wait for auto-start delay to elapse
        await asyncio.sleep(0.2)
        # Should still be STOPPED (auto-start was cancelled)
        assert sm.state == AssetState.STOPPED