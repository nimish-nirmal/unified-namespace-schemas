# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Legacy industrial protocol simulation for UNS assets.

Generates Modbus TCP register mappings and OPC-UA node identifiers for
each asset sensor, and builds standardized legacy protocol payloads that
represent data from existing industrial systems bridged into the
Unified Namespace.
"""

# <===> System Libraries <===> #
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Modbus function codes by sensor type
MODBUS_FUNCTION_CODES = {
    "temperature": 4,      # Input register (read-only)
    "vibration": 4,        # Input register (read-only)
    "pressure": 4,         # Input register (read-only)
    "fill_pressure": 4,    # Input register (read-only)
    "steam_pressure": 4,   # Input register (read-only)
    "discharge_pressure": 4,  # Input register (read-only)
    "pressure_drop": 4,    # Input register (read-only)
    "speed": 3,            # Holding register (read/write)
    "water_level": 3,      # Holding register (read/write)
    "dew_point": 4,        # Input register (read-only)
    "air_flow": 4,         # Input register (read-only)
}

# Modbus register base addresses (40001 = first holding register)
MODBUS_REGISTER_BASE = 40001

# OPC-UA namespaces
OPC_UA_NAMESPACE = 2  # Standard legacy OPC-UA server namespace


class LegacyProtocolMapper:
    """Maps UNS asset sensors to legacy protocol addresses.

    Generates deterministic Modbus TCP register addresses and OPC-UA node
    identifiers for each sensor based on the asset ID and sensor type.
    """

    def __init__(self, asset: Any):
        """Initialize the mapper for a specific asset.

        Args:
            asset: An AssetNode instance from the topology tree.
        """
        self.asset = asset
        self._register_counter = 0
        self._mappings: Dict[str, Dict[str, Any]] = {}

    def _next_register(self) -> int:
        """Return the next deterministic Modbus register address."""
        self._register_counter += 1
        return MODBUS_REGISTER_BASE + (self._register_counter - 1) * 2

    def _modbus_unit_id(self) -> int:
        """Derive a deterministic Modbus unit ID from the asset ID hash."""
        return (sum(ord(c) for c in self.asset.asset_id) % 240) + 1  # 1-240

    def _opc_ua_node_id(self, sensor_name: str) -> str:
        """Build an OPC-UA node identifier for a sensor."""
        # Standard OPC-UA node pattern: ns={namespace};s={asset_id}/{sensor_name}
        return f"ns={OPC_UA_NAMESPACE};s={self.asset.asset_id}/{sensor_name}"

    def _sensor_scale_factor(self, sensor_name: str, unit: str) -> float:
        """Derive a scale factor representing the raw PLC register scaling."""
        # Typical engineering unit scaling: temperature x10, pressure x100, etc.
        if unit == "°C":
            return 10.0
        elif unit in ("bar", "m³/min"):
            return 100.0
        elif unit == "mm/s":
            return 10.0
        elif unit in ("RPM", "%"):
            return 1.0
        return 1.0

    def _modbus_data_type(self, sensor_name: str) -> str:
        """Map sensor type to a Modbus register data type."""
        if sensor_name in ("speed", "water_level"):
            return "uint16"
        elif sensor_name in ("dew_point",):
            return "int16"
        return "float32"

    def _opc_ua_data_type(self, sensor_name: str) -> str:
        """Map sensor type to an OPC-UA data type."""
        if sensor_name in ("speed",):
            return "Float"
        return "Double"

    def get_mapping(self, sensor_name: str, unit: str = "") -> Dict[str, Any]:
        """Return the legacy protocol mapping for a sensor.

        Args:
            sensor_name: Logical sensor name (e.g., 'temperature').
            unit: Engineering unit for the sensor.

        Returns:
            Dict with 'modbus' and 'opc_ua' address mappings.
        """
        if sensor_name not in self._mappings:
            register = self._next_register()
            map_dict = {
                "modbus": {
                    "unit_id": self._modbus_unit_id(),
                    "register": register,
                    "function_code": MODBUS_FUNCTION_CODES.get(
                        sensor_name,
                        4,  # default to input register
                    ),
                    "data_type": self._modbus_data_type(sensor_name),
                    "scale_factor": self._sensor_scale_factor(sensor_name, unit),
                },
                "opc_ua": {
                    "namespace": OPC_UA_NAMESPACE,
                    "node_id": self._opc_ua_node_id(sensor_name),
                    "data_type": self._opc_ua_data_type(sensor_name),
                },
            }
            self._mappings[sensor_name] = map_dict
            logger.debug(
                "Mapped %s/%s -> modbus:400%02d (unit %d), opc_ua:%s",
                self.asset.asset_id, sensor_name,
                register - MODBUS_REGISTER_BASE + 1,
                map_dict["modbus"]["unit_id"],
                map_dict["opc_ua"]["node_id"],
            )
        return self._mappings[sensor_name]

    def get_all_mappings(self, sensor_names: List[str]) -> Dict[str, Dict[str, Any]]:
        """Return mappings for multiple sensors."""
        return {
            name: self.get_mapping(name)
            for name in sensor_names
        }


class LegacyProtocolSimulator:
    """Simulates legacy protocol reads (Modbus TCP, OPC-UA) for UNS assets.

    Reads the current physics sensor values and publishes them as though they
    were collected from a legacy gateway (e.g., PLC, OPC-UA server) bridged
    into the Unified Namespace.
    """

    def __init__(
        self,
        topology: Any,
        validator: Any,
        mqtt: Any,
    ):
        """Initialize the legacy protocol simulator.

        Args:
            topology: TopologyTree instance for topic resolution.
            validator: SchemaValidator instance for payload validation.
            mqtt: MqttPublisher instance for message publishing.
        """
        self.topology = topology
        self.validator = validator
        self.mqtt = mqtt
        self._mappers: Dict[str, LegacyProtocolMapper] = {}

    def _get_mapper(self, asset: Any) -> LegacyProtocolMapper:
        """Get (or create) the legacy mapper for an asset."""
        if asset.asset_id not in self._mappers:
            self._mappers[asset.asset_id] = LegacyProtocolMapper(asset)
        return self._mappers[asset.asset_id]

    async def publish_legacy_readings(
        self,
        asset: Any,
        sensor_readings: Dict[str, Dict[str, Any]],
    ) -> None:
        """Publish legacy protocol reads for all asset sensors.

        Args:
            asset: AssetNode from the topology tree.
            sensor_readings: Dict of {sensor_name: {value, unit}} from physics.
        """
        mapper = self._get_mapper(asset)
        now = datetime.now(timezone.utc).isoformat()

        for sensor_name, reading in sensor_readings.items():
            mapping = mapper.get_mapping(sensor_name, reading.get("unit", ""))

            # Build Modbus TCP payload (wrap address under protocol key)
            modbus_payload = self._build_payload(
                asset_id=asset.asset_id,
                sensor_name=sensor_name,
                reading=reading,
                protocol="modbus_tcp",
                protocol_address={"modbus": mapping["modbus"]},
                gateway="legacy-modbus-gateway-01",
                read_timestamp=now,
                bridge_timestamp=now,
            )

            # Publish to flat legacy topic: legacy/{asset_id}/modbus/{sensor_name}
            modbus_topic = self.topology.resolve_legacy_topic(
                asset.asset_id, sensor_name, protocol="modbus",
            )
            if modbus_topic:
                errors = self.validator.validate_payload("legacy", modbus_payload)
                if errors:
                    logger.debug(
                        "Legacy Modbus payload validation failed for %s/%s: %s",
                        asset.asset_id, sensor_name, errors,
                    )
                else:
                    await self.mqtt.publish(modbus_topic, modbus_payload)

            # Build OPC-UA payload (wrap address under protocol key)
            opcua_payload = self._build_payload(
                asset_id=asset.asset_id,
                sensor_name=sensor_name,
                reading=reading,
                protocol="opc_ua",
                protocol_address={"opc_ua": mapping["opc_ua"]},
                gateway="legacy-opcua-server-01",
                read_timestamp=now,
                bridge_timestamp=now,
            )

            # Publish to flat legacy topic: legacy/{asset_id}/opcua/{sensor_name}
            opcua_topic = self.topology.resolve_legacy_topic(
                asset.asset_id, sensor_name, protocol="opcua",
            )
            if opcua_topic:
                errors = self.validator.validate_payload("legacy", opcua_payload)
                if errors:
                    logger.debug(
                        "Legacy OPC-UA payload validation failed for %s/%s: %s",
                        asset.asset_id, sensor_name, errors,
                    )
                else:
                    await self.mqtt.publish(opcua_topic, opcua_payload)

    def _build_payload(
        self,
        asset_id: str,
        sensor_name: str,
        reading: Dict[str, Any],
        protocol: str,
        protocol_address: Dict[str, Any],
        gateway: str,
        read_timestamp: str,
        bridge_timestamp: str,
    ) -> Dict[str, Any]:
        """Build a legacy protocol payload matching the legacy schema."""
        return {
            "timestamp": bridge_timestamp,
            "asset_id": asset_id,
            "protocol": protocol,
            "sensor_name": sensor_name,
            "value": reading["value"],
            "unit": reading.get("unit", ""),
            "quality": "GOOD",
            "protocol_address": protocol_address,
            "metadata": {
                "gateway": gateway,
                "read_timestamp": read_timestamp,
                "bridge_timestamp": bridge_timestamp,
            },
        }