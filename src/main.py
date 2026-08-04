# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Application entry point for the UNS Telemetry Simulator.

Main AsyncIO event loop that coordinates:
- Physics engine ticks (1-second differential steps)
- Payload formatting and schema validation
- MQTT publishing of edge telemetry, state transitions, alerts, and birth certificates
- Concurrent FastAPI server for REST control
"""

# <===> System Libraries <===> #
from __future__ import annotations
import asyncio
import logging
import os
import signal
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# <===> Application Libraries <===> #
import uvicorn

# Load .env file if present (before reading any env vars)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Ensure the project root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.engine.topology import load_topology, TopologyTree, AssetNode
from src.engine.physics import load_physics_profiles, PhysicsInstance
from src.engine.state_machine import StateMachine, AssetState
from src.engine.legacy_protocol import LegacyProtocolSimulator
from src.formatters.validator import SchemaValidator
from src.publishers.mqtt_client import MqttPublisher
from src.api.server import create_app

logger = logging.getLogger(__name__)

# Default configuration
DEFAULT_TICK_INTERVAL = 1.0  # seconds
DEFAULT_START_DELAY = 3.0    # seconds for STARTING -> RUNNING transition
MQTT_RETRY_INTERVAL = 2.0    # seconds between MQTT connection retries
MQTT_MAX_RETRIES = 15        # maximum MQTT connection retry attempts


class SimulatorEngine:
    """Main simulation engine that coordinates all subsystems.

    Manages the lifecycle of all simulated assets, including physics updates,
    state machine transitions, payload validation, and MQTT publishing.
    """

    def __init__(
        self,
        topology: TopologyTree,
        physics_profiles: Dict[str, Any],
        validator: SchemaValidator,
        mqtt: MqttPublisher,
        tick_interval: float = DEFAULT_TICK_INTERVAL,
    ):
        self.topology = topology
        self.physics_profiles = physics_profiles
        self.validator = validator
        self.mqtt = mqtt
        self.tick_interval = tick_interval

        # Runtime registries: asset_id -> { state_machine, physics, node }
        self.assets: Dict[str, Dict[str, Any]] = {}

        # Legacy protocol simulator (Modbus TCP, OPC-UA bridging)
        self.legacy_simulator = LegacyProtocolSimulator(
            topology=topology,
            validator=validator,
            mqtt=mqtt,
        )

        # Shutdown flag
        self._shutdown = asyncio.Event()

    def initialize_assets(self) -> None:
        """Create state machines and physics instances for all assets."""
        for asset_node in self.topology.get_all_assets():
            profile = self.physics_profiles.get(asset_node.profile, {})
            if not profile:
                logger.warning(
                    "Profile '%s' not found for asset %s, using empty profile",
                    asset_node.profile, asset_node.asset_id,
                )

            physics = PhysicsInstance(profile=profile)
            sm = StateMachine(
                asset_id=asset_node.asset_id,
                initial_state=AssetState.STOPPED,
                start_delay_seconds=DEFAULT_START_DELAY,
                on_transition=self._on_state_transition,
            )

            self.assets[asset_node.asset_id] = {
                "state_machine": sm,
                "physics": physics,
                "node": asset_node,
            }

            logger.info(
                "Initialized asset %s (%s) with profile '%s'",
                asset_node.asset_id, asset_node.name, asset_node.profile,
            )

        logger.info("Total assets initialized: %d", len(self.assets))

    def _on_state_transition(
        self,
        asset_id: str,
        old_state: AssetState,
        new_state: AssetState,
        trigger: str,
    ) -> None:
        """Callback invoked by StateMachine on every state transition.

        Updates the physics engine's running state and schedules a state
        payload for publishing. Skips publishing if the engine is shutting down.
        """
        # Update physics state immediately (always allowed)
        registry = self.assets.get(asset_id)
        if registry:
            physics = registry.get("physics")
            if physics:
                physics.set_running(new_state == AssetState.RUNNING)

        # Skip async publishes during shutdown to avoid MQTT warnings
        if self._shutdown.is_set():
            return

        # Schedule async publish of state message
        asyncio.create_task(self._publish_state_message(
            asset_id, old_state, new_state, trigger,
        ))

    async def _publish_state_message(
        self,
        asset_id: str,
        old_state: AssetState,
        new_state: AssetState,
        trigger: str,
    ) -> None:
        """Build, validate, and publish a state transition message."""
        now = datetime.now(timezone.utc).isoformat()
        payload = {
            "timestamp": now,
            "asset_id": asset_id,
            "current_state": new_state.value,
            "previous_state": old_state.value,
            "transition_trigger": trigger,
        }

        # Validate
        errors = self.validator.validate_payload("state", payload)
        if errors:
            logger.warning("State payload validation failed for %s: %s", asset_id, errors)
            return

        # Publish
        topic = self.topology.resolve_topic(asset_id, "state")
        if topic:
            await self.mqtt.publish(topic, payload)

        # If transitioning to FAULT, also publish an alert
        if new_state == AssetState.FAULT:
            await self._publish_alert_message(asset_id, trigger)

    async def _publish_alert_message(
        self,
        asset_id: str,
        trigger: str,
    ) -> None:
        """Build, validate, and publish an alert message for fault conditions."""
        now = datetime.now(timezone.utc).isoformat()
        payload = {
            "timestamp": now,
            "asset_id": asset_id,
            "severity": 3,
            "alarm_code": "FAULT_" + trigger.upper().replace(" ", "_"),
            "message": f"Asset {asset_id} entered FAULT state. Trigger: {trigger}",
        }

        errors = self.validator.validate_payload("alert", payload)
        if errors:
            logger.warning("Alert payload validation failed for %s: %s", asset_id, errors)
            return

        topic = self.topology.resolve_topic(asset_id, "alert")
        if topic:
            await self.mqtt.publish(topic, payload)

    async def _publish_birth_certificate(self, asset_node: AssetNode) -> None:
        """Publish an asset birth certificate (retained message)."""
        now = datetime.now(timezone.utc).isoformat()
        payload = {
            "timestamp": now,
            "asset_id": asset_node.asset_id,
            "name": asset_node.name,
            "asset_type": asset_node.asset_type,
            "manufacturer": asset_node.metadata.get("manufacturer", ""),
            "model": asset_node.metadata.get("model", ""),
            "location": asset_node.metadata.get("location", ""),
            "profile": asset_node.profile,
            "publish_interval_ms": asset_node.publish_interval_ms,
            "metadata": asset_node.metadata,
        }

        errors = self.validator.validate_payload("asset", payload)
        if errors:
            logger.warning(
                "Birth certificate validation failed for %s: %s",
                asset_node.asset_id, errors,
            )
            return

        topic = self.topology.resolve_topic(asset_node.asset_id, "asset")
        if topic:
            await self.mqtt.publish_birth_certificate(topic, payload)
            logger.info(
                "Published birth certificate for %s to %s",
                asset_node.asset_id, topic,
            )

    async def publish_all_birth_certificates(self) -> None:
        """Publish birth certificates for all assets on startup."""
        logger.info("Publishing birth certificates for all assets...")
        for asset_node in self.topology.get_all_assets():
            await self._publish_birth_certificate(asset_node)

    async def _publish_edge_telemetry(self, asset_id: str) -> None:
        """Publish edge telemetry for a single asset's sensors."""
        registry = self.assets.get(asset_id)
        if not registry:
            return

        physics = registry["physics"]
        node = registry["node"]
        sm = registry["state_machine"]

        # Only publish telemetry when running
        if sm.state != AssetState.RUNNING:
            return

        # Step physics and get sensor readings
        sensor_readings = physics.step(dt=self.tick_interval)

        now = datetime.now(timezone.utc).isoformat()
        for sensor_name, reading in sensor_readings.items():
            payload = {
                "timestamp": now,
                "name": sensor_name,
                "value": reading["value"],
                "unit": reading["unit"],
                "quality": "GOOD",
                "metadata": {
                    "asset_id": asset_id,
                    "sensor_id": f"{asset_id}/{sensor_name}",
                    "fault_active": physics.fault_active,
                },
            }

            # Validate
            errors = self.validator.validate_payload("edge", payload)
            if errors:
                logger.debug(
                    "Edge payload validation failed for %s/%s: %s",
                    asset_id, sensor_name, errors,
                )
                continue

            # Publish to topic: .../edge/{sensor_name}
            topic = self.topology.resolve_topic(
                asset_id, "edge", sensor_name=sensor_name,
            )
            if topic:
                await self.mqtt.publish(topic, payload)

        # Publish legacy protocol reads (Modbus TCP, OPC-UA) for this asset
        await self.legacy_simulator.publish_legacy_readings(node, sensor_readings)

        # Check for threshold violations and publish alerts
        await self._check_thresholds(asset_id, physics, node)

    async def _check_thresholds(
        self,
        asset_id: str,
        physics: PhysicsInstance,
        node: AssetNode,
    ) -> None:
        """Check sensor values against operating limits and publish alerts."""
        now = datetime.now(timezone.utc).isoformat()
        temp = physics.current_temp_c

        if temp >= physics.max_temp_c:
            payload = {
                "timestamp": now,
                "asset_id": asset_id,
                "severity": 5,
                "alarm_code": "OVERHEAT_CRITICAL",
                "message": f"Asset {asset_id} temperature {temp:.1f}°C exceeds critical limit {physics.max_temp_c}°C",
                "threshold_upper": physics.max_temp_c,
                "current_value": temp,
            }
            errors = self.validator.validate_payload("alert", payload)
            if not errors:
                topic = self.topology.resolve_topic(asset_id, "alert")
                if topic:
                    await self.mqtt.publish(topic, payload)

    async def _tick_cycle(self) -> None:
        """Execute one full simulation tick for all assets.

        Iterates over all assets and publishes edge telemetry according to
        each asset's configured publish_interval_ms.
        """
        for asset_id, registry in self.assets.items():
            node = registry["node"]
            sm = registry["state_machine"]

            if sm.state == AssetState.RUNNING:
                await self._publish_edge_telemetry(asset_id)

    async def run(self) -> None:
        """Main simulation loop. Runs until shutdown is requested."""
        logger.info("Simulator engine starting with %d assets", len(self.assets))

        # Publish birth certificates on startup
        await self.publish_all_birth_certificates()

        # Auto-start all assets
        for asset_id, registry in self.assets.items():
            sm = registry["state_machine"]
            await sm.transition_to(AssetState.STARTING, trigger="auto_start")

        logger.info("All assets auto-starting. Entering main tick loop.")

        try:
            while not self._shutdown.is_set():
                tick_start = asyncio.get_event_loop().time()

                await self._tick_cycle()

                # Sleep for the remainder of the tick interval
                elapsed = asyncio.get_event_loop().time() - tick_start
                sleep_time = max(0.0, self.tick_interval - elapsed)
                await asyncio.sleep(sleep_time)
        except asyncio.CancelledError:
            logger.info("Simulator engine tick loop cancelled")
        finally:
            logger.info("Simulator engine tick loop ended")

    async def shutdown(self) -> None:
        """Gracefully shut down the simulator engine."""
        logger.info("Shutting down simulator engine...")
        self._shutdown.set()

        # Stop all assets and wait for state transition publishes to complete
        for asset_id, registry in self.assets.items():
            sm = registry["state_machine"]
            if sm.state in (AssetState.RUNNING, AssetState.STARTING):
                await sm.transition_to(AssetState.STOPPED, trigger="shutdown")

        # Give pending state transition publishes time to complete
        await asyncio.sleep(0.5)

        logger.info("Simulator engine shutdown complete")

    @property
    def is_online(self) -> bool:
        return not self._shutdown.is_set()


async def wait_for_mqtt(mqtt: MqttPublisher, shutdown_event: asyncio.Event, max_retries: int = MQTT_MAX_RETRIES) -> bool:
    """Retry MQTT connection until established or max retries exhausted.

    Args:
        mqtt: MqttPublisher instance (already started).
        shutdown_event: Event that signals shutdown was requested.
        max_retries: Maximum connection retry attempts.

    Returns:
        True if connected, False if all retries exhausted or shutdown requested.
    """
    for attempt in range(1, max_retries + 1):
        # Check for shutdown signal before each attempt
        if shutdown_event.is_set():
            logger.info("Shutdown requested during MQTT connection attempts")
            return False

        connected = await mqtt.wait_for_connection(timeout=MQTT_RETRY_INTERVAL)
        if connected:
            logger.info("MQTT broker connected after %d attempt(s)", attempt)
            return True
        logger.warning(
            "MQTT connection attempt %d/%d failed. Retrying in %ds...",
            attempt, max_retries, MQTT_RETRY_INTERVAL,
        )

        # Check for shutdown signal during retry wait
        try:
            await asyncio.wait_for(shutdown_event.wait(), timeout=MQTT_RETRY_INTERVAL)
            logger.info("Shutdown requested during MQTT connection attempts")
            return False
        except asyncio.TimeoutError:
            # Expected - shutdown_event wasn't set, continue retrying
            pass

    logger.error(
        "MQTT broker unreachable after %d attempts. "
        "Exiting — MQTT is required for operation.", max_retries,
    )
    return False


async def main():
    """Application entry point.

    Loads configuration, initializes all subsystems, waits for MQTT,
    then runs the simulation loop concurrently with the FastAPI server.
    """
    # Configure logging
    log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=getattr(logging, log_level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    logger.info("=" * 60)
    logger.info("UNS Telemetry Simulator v1.0.0")
    logger.info("=" * 60)

    # 1. Load topology
    logger.info("Loading plant topology...")
    config_path = os.environ.get("CONFIG_PATH")
    topology = load_topology(path=config_path)
    logger.info("Topology loaded: %d assets", topology.asset_count())

    # 2. Load physics profiles
    logger.info("Loading physics profiles...")
    physics_profiles = load_physics_profiles()
    logger.info("Profiles loaded: %d", len(physics_profiles))

    # 3. Initialize schema validator
    logger.info("Initializing schema validator...")
    validator = SchemaValidator()
    logger.info("Schemas loaded: %s", validator.get_loaded_schemas())

    # 4. Register signal handlers BEFORE any long-running operations
    shutdown_event = asyncio.Event()

    async def shutdown_handler():
        """Handle graceful shutdown on SIGINT/SIGTERM."""
        # Prevent multiple shutdown attempts
        if shutdown_event.is_set():
            logger.info("Shutdown already in progress...")
            return
        
        logger.info("Received shutdown signal — initiating graceful shutdown...")
        shutdown_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, lambda: asyncio.create_task(shutdown_handler()))
        except NotImplementedError:
            # Signal handlers not supported on Windows
            pass

    # 5. Initialize MQTT publisher and wait for connection
    logger.info("Initializing MQTT publisher...")
    mqtt = MqttPublisher()
    mqtt.start()
    mqtt_connected = await wait_for_mqtt(mqtt, shutdown_event)
    if not mqtt_connected:
        mqtt.stop()
        logger.error("Cannot start simulator without MQTT broker. Exiting.")
        sys.exit(1)

    # 6. Create simulator engine and initialize assets
    engine = SimulatorEngine(
        topology=topology,
        physics_profiles=physics_profiles,
        validator=validator,
        mqtt=mqtt,
    )
    engine.initialize_assets()

    # 7. Create FastAPI app with asset registry
    app = create_app(asset_registry=engine.assets, simulator_engine=engine)

    # 8. Run engine and API server concurrently
    api_host = os.environ.get("API_HOST", "127.0.0.1")
    api_port = int(os.environ.get("API_PORT", "8000"))

    logger.info("Starting API server on %s:%s", api_host, api_port)
    logger.info("Starting simulation tick loop (interval=%ss)", engine.tick_interval)

    # Configure uvicorn server
    uvicorn_config = uvicorn.Config(
        app=app,
        host=api_host,
        port=api_port,
        log_level=log_level.lower(),
    )
    uvicorn_server = uvicorn.Server(uvicorn_config)

    # Track the two main concurrent tasks
    engine_task = asyncio.create_task(engine.run())
    api_task = asyncio.create_task(uvicorn_server.serve())

    async def wait_for_shutdown():
        """Wait for shutdown signal, then gracefully stop everything."""
        await shutdown_event.wait()
        logger.info("Received shutdown signal — initiating graceful shutdown...")

        # 1. Stop the engine tick loop and wait for state publishes
        await engine.shutdown()

        # 2. Stop MQTT publisher AFTER state transitions complete
        mqtt.stop()

        # 3. Shutdown the API server
        uvicorn_server.should_exit = True

        # 4. Cancel tasks immediately and exit
        logger.info("Cancelling engine and API tasks...")
        for task in [engine_task, api_task]:
            if not task.done():
                task.cancel()
        
        # Wait for tasks to acknowledge cancellation (with short timeout)
        try:
            await asyncio.wait_for(
                asyncio.gather(engine_task, api_task, return_exceptions=True),
                timeout=2.0
            )
        except asyncio.TimeoutError:
            logger.warning("Tasks did not cancel within timeout, forcing exit")
        except asyncio.CancelledError:
            pass
        
        logger.info("All tasks cancelled, exiting...")

    try:
        # Run both tasks concurrently, plus shutdown watcher
        await asyncio.gather(engine_task, api_task, wait_for_shutdown())
    except asyncio.CancelledError:
        # Expected during normal shutdown
        pass
    except Exception as exc:
        logger.exception("Fatal error during execution: %s", exc)
    finally:
        logger.info("Simulator shutdown complete")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Application terminated by user")
    except Exception as exc:
        logger.exception("Fatal error: %s", exc)
        sys.exit(1)