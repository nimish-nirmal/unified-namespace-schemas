# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""FastAPI REST API server for UNS simulator control and monitoring.

Provides HTTP endpoints for health checks, asset inspection, state transitions,
and fault injection. Designed to run alongside the simulation engine.
"""

# <===> System Libraries <===> #
from __future__ import annotations
import logging
from typing import Any, Dict, List, Optional

# <===> Application Libraries <===> #
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from src.engine.state_machine import AssetState

logger = logging.getLogger(__name__)


# ---------- Pydantic Models for API ----------

class StateTransitionRequest(BaseModel):
    """Request body for manual state transition."""
    target_state: AssetState = Field(
        ..., description="Target operational state",
    )
    trigger: str = Field(
        "manual", description="Transition trigger reason",
    )


class FaultInjectionRequest(BaseModel):
    """Request body for fault injection."""
    fault_type: str = Field(
        ..., description="Fault type: bearing_wear, overheat, cavitation",
    )
    fault_code: str = Field(
        "FAULT_INJECTED", description="Fault code for alert generation",
    )


# ---------- FastAPI Application Factory ----------

def create_app(
    asset_registry: Optional[Dict[str, Any]] = None,
    simulator_engine: Optional[Any] = None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    Args:
        asset_registry: Dictionary mapping asset_id -> {
            'state_machine': StateMachine,
            'physics': PhysicsInstance,
            'topology': AssetNode,
        }
        simulator_engine: Reference to the main SimulatorEngine for
                          lifecycle coordination.

    Returns:
        Configured FastAPI application instance.
    """
    app = FastAPI(
        title="UNS Simulator Control API",
        description="REST API for controlling and monitoring the Unified Namespace telemetry simulator",
        version="1.0.0",
    )

    assets: Dict[str, Any] = asset_registry or {}

    @app.get("/health", summary="Health check")
    async def health_check():
        """Return simulator health status and active asset count."""
        running = sum(
            1 for a in assets.values()
            if a.get("state_machine", a.get("sm")) and 
               a["state_machine"].state == AssetState.RUNNING
        )
        total = len(assets)
        return {
            "status": "healthy",
            "total_assets": total,
            "running_assets": running,
            "faulted_assets": sum(
                1 for a in assets.values()
                if a.get("state_machine") and
                   a["state_machine"].state == AssetState.FAULT
            ),
        }

    @app.get(
        "/api/v1/assets",
        summary="List all assets",
        response_model=Dict[str, Dict[str, Any]],
    )
    async def list_assets():
        """Return all running assets and their current operational state."""
        result = {}
        for asset_id, registry in assets.items():
            sm = registry.get("state_machine")
            physics = registry.get("physics")
            node = registry.get("node")

            state_info = sm.get_state_info() if sm else {}
            physics_status = physics.get_status() if physics else {}

            result[asset_id] = {
                "name": node.name if node else asset_id,
                "asset_type": node.asset_type if node else "Unknown",
                "profile": node.profile if node else "Unknown",
                "state": state_info,
                "physics": physics_status,
            }
        return result

    @app.post(
        "/api/v1/assets/{asset_id}/state",
        summary="Force state transition",
    )
    async def force_state_transition(
        asset_id: str,
        request: StateTransitionRequest,
    ):
        """Manually force an asset state transition."""
        registry = assets.get(asset_id)
        if registry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Asset {asset_id} not found",
            )

        sm = registry.get("state_machine")
        if sm is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"State machine not initialized for asset {asset_id}",
            )

        success = await sm.transition_to(
            target=request.target_state,
            trigger=request.trigger,
        )

        if not success:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Invalid transition to {request.target_state.value} "
                    f"from current state {sm.state.value}"
                ),
            )

        return {
            "asset_id": asset_id,
            "previous_state": sm.previous_state.value,
            "current_state": sm.state.value,
            "success": True,
        }

    @app.post(
        "/api/v1/assets/{asset_id}/inject-fault",
        summary="Inject fault condition",
    )
    async def inject_fault(
        asset_id: str,
        request: FaultInjectionRequest,
    ):
        """Inject an active fault condition into an asset."""
        registry = assets.get(asset_id)
        if registry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Asset {asset_id} not found",
            )

        sm = registry.get("state_machine")
        physics = registry.get("physics")

        if sm is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"State machine not initialized for asset {asset_id}",
            )

        # Inject fault into physics simulation
        if physics:
            physics.inject_fault(request.fault_type)

        # Transition state machine to FAULT
        fault_success = await sm.inject_fault(fault_code=request.fault_code)

        return {
            "asset_id": asset_id,
            "fault_type": request.fault_type,
            "fault_code": request.fault_code,
            "state_transitioned": fault_success,
            "current_state": sm.state.value,
        }

    return app


def run_server(
    app: FastAPI,
    host: str = "127.0.0.1",
    port: int = 8000,
    log_level: str = "info",
) -> None:
    """Run the FastAPI server using uvicorn.

    Args:
        app: FastAPI application instance.
        host: Bind address.
        port: Listen port.
        log_level: Uvicorn log level.
    """
    import uvicorn
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level=log_level,
    )