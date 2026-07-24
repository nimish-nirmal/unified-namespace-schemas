# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Operational state machine for industrial assets.

Manages state machine lifecycle: STOPPED -> STARTING -> RUNNING -> FAULT
Handles state transition delays and fault condition triggers.
"""

# <===> System Libraries <===> #
from __future__ import annotations
import asyncio
import logging
from enum import Enum
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)


class AssetState(str, Enum):
    """Operational states for industrial assets per ISA-95 guidelines."""

    STOPPED = "STOPPED"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    FAULT = "FAULT"
    MAINTENANCE = "MAINTENANCE"


# Valid state transitions
ALLOWED_TRANSITIONS: Dict[AssetState, set] = {
    AssetState.STOPPED: {AssetState.STARTING, AssetState.MAINTENANCE},
    AssetState.STARTING: {AssetState.RUNNING, AssetState.FAULT, AssetState.STOPPED},
    AssetState.RUNNING: {AssetState.FAULT, AssetState.STOPPED, AssetState.MAINTENANCE},
    AssetState.FAULT: {AssetState.STOPPED, AssetState.MAINTENANCE},
    AssetState.MAINTENANCE: {AssetState.STOPPED},
}


class StateMachine:
    """Finite state machine for asset operational lifecycle.

    Supports automatic transitions (e.g., STARTING -> RUNNING after a delay)
    and manual transitions via the API.
    """

    def __init__(
        self,
        asset_id: str,
        initial_state: AssetState = AssetState.STOPPED,
        start_delay_seconds: float = 3.0,
        on_transition: Optional[Callable[[str, AssetState, AssetState, str], None]] = None,
    ):
        self.asset_id = asset_id
        self._state: AssetState = initial_state
        self._previous_state: AssetState = initial_state
        self.start_delay_seconds = start_delay_seconds
        self._on_transition = on_transition
        self._lock = asyncio.Lock()
        self._start_task: Optional[asyncio.Task] = None

    @property
    def state(self) -> AssetState:
        return self._state

    @property
    def previous_state(self) -> AssetState:
        return self._previous_state

    async def transition_to(
        self,
        target: AssetState,
        trigger: str = "manual",
        fault_code: Optional[str] = None,
    ) -> bool:
        """Attempt a state transition.

        Args:
            target: The target state to transition to.
            trigger: Human-readable reason for the transition.
            fault_code: Optional fault code if transitioning to FAULT.

        Returns:
            True if transition was valid and executed, False otherwise.
        """
        async with self._lock:
            if target not in ALLOWED_TRANSITIONS.get(self._state, set()):
                logger.warning(
                    "Invalid transition %s -> %s for asset %s",
                    self._state.value, target.value, self.asset_id,
                )
                return False

            # Cancel any pending auto-start task
            if self._start_task and not self._start_task.done():
                self._start_task.cancel()

            old_state = self._state
            self._previous_state = old_state
            self._state = target

            logger.info(
                "Asset %s state transition: %s -> %s (trigger: %s)",
                self.asset_id, old_state.value, target.value, trigger,
            )

            if self._on_transition:
                self._on_transition(self.asset_id, old_state, target, trigger)

            # If transitioning to STARTING, schedule auto-transition to RUNNING
            if target == AssetState.STARTING:
                self._start_task = asyncio.create_task(
                    self._auto_start_delay()
                )

            return True

    async def _auto_start_delay(self) -> None:
        """After the configured delay, automatically move to RUNNING."""
        try:
            await asyncio.sleep(self.start_delay_seconds)
            async with self._lock:
                if self._state == AssetState.STARTING:
                    old_state = self._state
                    self._previous_state = old_state
                    self._state = AssetState.RUNNING
                    logger.info(
                        "Asset %s auto-started: STARTING -> RUNNING",
                        self.asset_id,
                    )
                    if self._on_transition:
                        self._on_transition(
                            self.asset_id, old_state, AssetState.RUNNING, "auto_start_complete"
                        )
        except asyncio.CancelledError:
            logger.debug("Auto-start cancelled for asset %s", self.asset_id)

    async def inject_fault(self, fault_code: str = "FAULT_GENERIC") -> bool:
        """Force a transition to FAULT state from any running state."""
        if self._state in (AssetState.RUNNING, AssetState.STARTING):
            return await self.transition_to(
                AssetState.FAULT, trigger="fault_injection", fault_code=fault_code,
            )
        logger.warning(
            "Cannot inject fault on asset %s in state %s",
            self.asset_id, self._state.value,
        )
        return False

    async def reset_to_stopped(self) -> bool:
        """Reset the state machine to STOPPED (acknowledge fault)."""
        return await self.transition_to(
            AssetState.STOPPED, trigger="fault_acknowledge",
        )

    def get_state_info(self) -> Dict[str, Any]:
        """Return current state information as a dictionary."""
        return {
            "asset_id": self.asset_id,
            "current_state": self._state.value,
            "previous_state": self._previous_state.value,
        }