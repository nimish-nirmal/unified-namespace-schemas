# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Asynchronous MQTT publisher for UNS telemetry messages.

Built on paho-mqtt v2.0+. Configured via environment variables with automated
reconnect handling and QoS 0/1 support.
"""

# <===> System Libraries <===> #
from __future__ import annotations
import os
import json
import asyncio
import logging
import threading
from typing import Any, Callable, Dict, Optional

# <===> Application Libraries <===> #
import paho.mqtt.client as mqtt

logger = logging.getLogger(__name__)

# Default MQTT configuration from environment variables
MQTT_HOST = os.environ.get("MQTT_HOST", "localhost")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_USER = os.environ.get("MQTT_USER", "")
MQTT_PASSWORD = os.environ.get("MQTT_PASSWORD", "")
MQTT_KEEPALIVE = int(os.environ.get("MQTT_KEEPALIVE", "60"))
MQTT_QOS = int(os.environ.get("MQTT_QOS", "1"))
MQTT_CLIENT_ID = os.environ.get("MQTT_CLIENT_ID", "uns-simulator")
MQTT_RETAIN = os.environ.get("MQTT_RETAIN", "false").lower() == "true"


class MqttPublisher:
    """Async-compatible MQTT publisher with automatic reconnection.

    Uses paho-mqtt's threaded network loop internally, with asyncio-compatible
    wrappers for publish operations.
    """

    def __init__(
        self,
        host: str = MQTT_HOST,
        port: int = MQTT_PORT,
        username: Optional[str] = None,
        password: Optional[str] = None,
        client_id: Optional[str] = None,
        qos: int = MQTT_QOS,
        keepalive: int = MQTT_KEEPALIVE,
        retain: bool = MQTT_RETAIN,
        on_connect_callback: Optional[Callable] = None,
        on_disconnect_callback: Optional[Callable] = None,
    ):
        self.host = host
        self.port = port
        self.username = username or (MQTT_USER if MQTT_USER else None)
        self.password = password or (MQTT_PASSWORD if MQTT_PASSWORD else None)
        # Generate unique client ID to avoid conflicts when running multiple instances
        # Only use provided client_id if explicitly passed (not from env var default)
        if client_id is None or client_id == MQTT_CLIENT_ID:
            import socket
            import uuid
            hostname = socket.gethostname()
            unique_id = str(uuid.uuid4())[:8]
            self.client_id = f"{MQTT_CLIENT_ID}-{hostname}-{unique_id}"
        else:
            self.client_id = client_id
        self.qos = qos
        self.keepalive = keepalive
        self.retain = retain
        self._on_connect_callback = on_connect_callback
        self._on_disconnect_callback = on_disconnect_callback

        # Create paho client with callback API v2
        self._client = mqtt.Client(
            client_id=self.client_id,
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        )

        # Configure authentication if provided
        if self.username:
            self._client.username_pw_set(self.username, self.password)

        # Attach event handlers
        self._client.on_connect = self._on_connect  # type: ignore[assignment]
        self._client.on_disconnect = self._on_disconnect  # type: ignore[assignment]
        self._client.on_publish = self._on_publish  # type: ignore[assignment]

        # Connection state: use threading.Event for reliable cross-thread
        # signaling from paho's network thread into asyncio.
        self._connected_event = threading.Event()
        self._connected_event.clear()
        self._stopped = False

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: Dict[str, Any],
        reason_code: mqtt.ReasonCodes,
        properties: Any = None,
    ) -> None:
        """Callback when the client receives a CONNACK response."""
        if reason_code == 0:
            logger.info(
                "Connected to MQTT broker at %s:%s (rc=%s)",
                self.host, self.port, reason_code,
            )
            self._connected_event.set()
            if self._on_connect_callback:
                self._on_connect_callback()
        else:
            logger.error(
                "Failed to connect to MQTT broker: rc=%s", reason_code,
            )
            self._connected_event.clear()

    def _on_disconnect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: Dict[str, Any],
        reason_code: mqtt.ReasonCodes,
        properties: Any = None,
    ) -> None:
        """Callback when the client disconnects from the broker."""
        logger.warning(
            "Disconnected from MQTT broker (rc=%s). Will auto-reconnect.",
            reason_code,
        )
        self._connected_event.clear()
        if self._on_disconnect_callback:
            self._on_disconnect_callback()

    def _on_publish(
        self,
        client: mqtt.Client,
        userdata: Any,
        mid: int,
        reason_code: mqtt.ReasonCodes,
        properties: Any = None,
    ) -> None:
        """Callback when a message is published."""
        if reason_code != 0:
            logger.warning("Publish failed for mid=%s: rc=%s", mid, reason_code)

    def start(self) -> None:
        """Start the MQTT client and connect to the broker."""
        logger.info("Starting MQTT publisher: %s:%s", self.host, self.port)
        try:
            self._client.connect_async(self.host, self.port, self.keepalive)
            self._client.loop_start()
        except Exception as exc:
            logger.error("Failed to start MQTT client: %s", exc)
            raise

    async def wait_for_connection(self, timeout: float = 10.0) -> bool:
        """Wait for the MQTT connection to be established and ready.

        Uses a threading.Event so the paho network thread can signal the
        asyncio coroutine reliably. After the CONNACK is received, verifies
        the connection is stable and actually accepts publishes before returning.

        Args:
            timeout: Maximum seconds to wait.

        Returns:
            True if connected and ready, False if timeout.
        """
        loop = asyncio.get_running_loop()

        # Phase 1: Wait for initial CONNACK
        try:
            await asyncio.wait_for(
                loop.run_in_executor(None, self._connected_event.wait),
                timeout=timeout,
            )
        except asyncio.TimeoutError:
            logger.warning("Timed out waiting for MQTT connection")
            return False

        if not self._connected_event.is_set():
            return False

        # Phase 2: Verify connection is stable (not a transient connect/disconnect)
        stable_time = 1.5  # seconds of stable connection required
        deadline = loop.time() + stable_time
        while loop.time() < deadline:
            if not self._connected_event.is_set():
                logger.warning("MQTT connection dropped during warmup")
                return False
            await asyncio.sleep(0.1)

        # Phase 3: Verify the connection is actually ready by checking
        # the internal paho client state. This catches the race where
        # CONNACK fires before the network thread is fully initialized.
        if not self._client.is_connected():
            logger.warning("MQTT reported connected but paho client not ready")
            return False

        # Phase 4: Proof-of-life — publish a test message to verify the
        # connection actually works. This catches the race where CONNACK
        # fires but the network thread isn't ready to accept publishes.
        test_topic = f"{self.client_id}/connection-test"
        test_payload = json.dumps({"test": True})
        for _ in range(5):
            result = self._client.publish(test_topic, payload=test_payload, qos=0, retain=False)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info("MQTT connection proof-of-life successful")
                return True
            await asyncio.sleep(0.2)

        logger.warning("MQTT connection test publish failed")
        return False

    async def publish(
        self,
        topic: str,
        payload: Dict[str, Any],
        qos: Optional[int] = None,
        retain: Optional[bool] = None,
    ) -> bool:
        """Publish a JSON-encoded message to the specified topic.

        Args:
            topic: MQTT topic string.
            payload: Dictionary payload to serialize as JSON.
            qos: Quality of Service (0 or 1). Defaults to instance setting.
            retain: Whether to set the MQTT retain flag. Defaults to instance setting.

        Returns:
            True if the message was queued for publishing.
        """
        if not self._connected_event.is_set():
            logger.warning("MQTT not connected, dropping message to %s", topic)
            return False

        # Use instance default if not explicitly provided
        if retain is None:
            retain = self.retain

        try:
            payload_str = json.dumps(payload, default=str)
            result = self._client.publish(
                topic,
                payload=payload_str,
                qos=qos if qos is not None else self.qos,
                retain=retain,
            )
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.debug("Published to %s (mid=%s)", topic, result.mid)
                return True
            else:
                logger.warning(
                    "Publish to %s failed: rc=%s", topic, result.rc,
                )
                return False
        except Exception as exc:
            logger.error("Error publishing to %s: %s", topic, exc)
            return False

    async def publish_birth_certificate(
        self,
        topic: str,
        asset_data: Dict[str, Any],
    ) -> bool:
        """Publish an asset birth certificate with retain flag.

        Birth certificates are retained so that new subscribers immediately
        receive the current asset inventory.
        """
        return await self.publish(topic, asset_data, retain=True)

    def stop(self) -> None:
        """Gracefully stop the MQTT client without hanging on shutdown.

        The paho network thread can be blocked on a socket read, a TCP connect,
        or the reconnection back-off. Running the blocking stop operations in a
        dedicated thread with a hard timeout guarantees shutdown always returns
        promptly, even if the broker or socket is unresponsive.
        """
        logger.info("Stopping MQTT publisher")
        self._stopped = True
        self._connected_event.clear()

        # Attempt to close the underlying socket immediately — unblocks the
        # network thread if it is blocked on read()/write().
        if hasattr(self._client, "_sock_close"):
            try:
                self._client._sock_close()
            except Exception as exc:
                logger.debug("Socket close during shutdown: %s", exc)
        elif hasattr(self._client, "_sock"):
            try:
                sock = self._client._sock
                if sock is not None:
                    sock.close()
            except Exception as exc:
                logger.debug("Socket close during shutdown: %s", exc)

        # Run the blocking paho teardown in a background thread with a hard
        # timeout. loop_stop() can block indefinitely if the network thread is
        # stuck on connect() or a read — we never want shutdown to hang.
        def _blocking_stop() -> None:
            # Stop the network loop.
            try:
                self._client.loop_stop(force=True)
            except TypeError:
                # Older paho-mqtt versions don't accept the force parameter
                try:
                    self._client.loop_stop()
                except Exception as exc:
                    logger.debug("Loop stop during shutdown: %s", exc)
            except Exception as exc:
                logger.debug("Loop stop during shutdown: %s", exc)

            # Send DISCONNECT (best-effort; socket may already be closed).
            try:
                self._client.disconnect()
            except Exception as exc:
                logger.debug("Disconnect during shutdown: %s", exc)

        stop_thread = threading.Thread(target=_blocking_stop, daemon=True)
        stop_thread.start()
        stop_thread.join(timeout=1.0)  # Hard 1s cap on MQTT shutdown

        if stop_thread.is_alive():
            logger.warning(
                "MQTT teardown did not finish within 1s — forcing exit",
            )
        else:
            logger.debug("MQTT teardown completed")

    @property
    def is_connected(self) -> bool:
        return self._connected_event.is_set()
