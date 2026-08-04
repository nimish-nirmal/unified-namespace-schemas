# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Unit tests for the legacy protocol simulator (Modbus TCP, OPC-UA)."""

from __future__ import annotations

import asyncio
import os
import tempfile
import pytest
import yaml
from typing import Dict, Any

from src.engine.legacy_protocol import (
    LegacyProtocolMapper,
    LegacyProtocolSimulator,
    MODBUS_REGISTER_BASE,
    OPC_UA_NAMESPACE,
)
from src.engine.topology import AssetNode, TopologyTree, load_topology
from src.formatters.validator import SchemaValidator


SAMPLE_TOPOLOGY_YAML = """
enterprise: TestEnterprise
site: TestSite
areas:
  - name: Area-01
    description: Test area
    lines:
      - name: Line-01
        cells:
          - name: Cell-01
            assets:
              - id: PUMP-001
                name: Main Pump
                type: CentrifugalPump
                profile: centrifugal_pump
                publish_interval_ms: 1000
                metadata:
                  manufacturer: Grundfos
"""


@pytest.fixture
def asset():
    """Create a sample asset node."""
    return AssetNode(
        asset_id="PUMP-001",
        name="Main Pump",
        asset_type="CentrifugalPump",
        profile="centrifugal_pump",
        publish_interval_ms=1000,
        enterprise="TestEnterprise",
        site="TestSite",
        area="Area-01",
        line="Line-01",
        cell="Cell-01",
    )


class TestLegacyProtocolMapper:
    """Tests for the LegacyProtocolMapper class."""

    def test_modbus_register_assignment(self, asset):
        mapper = LegacyProtocolMapper(asset)
        temp_mapping = mapper.get_mapping("temperature", "°C")
        vib_mapping = mapper.get_mapping("vibration", "mm/s")

        # Each sensor gets a unique register address
        assert temp_mapping["modbus"]["register"] != vib_mapping["modbus"]["register"]
        assert temp_mapping["modbus"]["register"] >= MODBUS_REGISTER_BASE
        assert vib_mapping["modbus"]["register"] > temp_mapping["modbus"]["register"]

    def test_modbus_register_deterministic(self, asset):
        mapper1 = LegacyProtocolMapper(asset)
        mapper2 = LegacyProtocolMapper(asset)
        m1 = mapper1.get_mapping("temperature", "°C")
        m2 = mapper2.get_mapping("temperature", "°C")
        assert m1 == m2

    def test_modbus_unit_id_in_range(self, asset):
        mapper = LegacyProtocolMapper(asset)
        mapping = mapper.get_mapping("temperature", "°C")
        assert 1 <= mapping["modbus"]["unit_id"] <= 240

    def test_modbus_function_code_for_temperature(self, asset):
        mapper = LegacyProtocolMapper(asset)
        mapping = mapper.get_mapping("temperature", "°C")
        assert mapping["modbus"]["function_code"] == 4  # Input register

    def test_modbus_function_code_for_speed(self, asset):
        mapper = LegacyProtocolMapper(asset)
        mapping = mapper.get_mapping("speed", "RPM")
        assert mapping["modbus"]["function_code"] == 3  # Holding register

    def test_opc_ua_node_id(self, asset):
        mapper = LegacyProtocolMapper(asset)
        mapping = mapper.get_mapping("temperature", "°C")
        assert mapping["opc_ua"]["node_id"] == "ns=2;s=PUMP-001/temperature"

    def test_opc_ua_namespace(self, asset):
        mapper = LegacyProtocolMapper(asset)
        mapping = mapper.get_mapping("temperature", "°C")
        assert mapping["opc_ua"]["namespace"] == OPC_UA_NAMESPACE

    def test_scale_factor(self, asset):
        mapper = LegacyProtocolMapper(asset)
        temp_mapping = mapper.get_mapping("temperature", "°C")
        assert temp_mapping["modbus"]["scale_factor"] == 10.0


class TestLegacyProtocolSimulator:
    """Tests for the LegacyProtocolSimulator class."""

    @pytest.fixture
    def topology_tree(self):
        """Create a TopologyTree from the sample YAML."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(SAMPLE_TOPOLOGY_YAML)
            temp_path = f.name

        try:
            tree = load_topology(path=temp_path)
            yield tree
        finally:
            os.unlink(temp_path)

    @pytest.fixture
    def validator(self):
        return SchemaValidator()

    @pytest.fixture
    def mock_mqtt(self):
        """Create a mock MQTT publisher that records published topics."""
        published = []

        class MockMqtt:
            async def publish(self, topic, payload, **kwargs):
                published.append((topic, payload))
                return True

            async def publish_birth_certificate(self, topic, payload, **kwargs):
                return await self.publish(topic, payload, **kwargs)

        return MockMqtt(), published

    @pytest.mark.asyncio
    async def test_publish_legacy_readings_publishes_two_protocols(
        self, topology_tree, validator, mock_mqtt
    ):
        mqtt, published = mock_mqtt
        simulator = LegacyProtocolSimulator(
            topology=topology_tree,
            validator=validator,
            mqtt=mqtt,
        )
        asset = topology_tree.find_asset("PUMP-001")

        sensor_readings = {
            "temperature": {"value": 45.2, "unit": "°C"},
            "pressure": {"value": 6.1, "unit": "bar"},
        }

        await simulator.publish_legacy_readings(asset, sensor_readings)

        # Should publish 2 sensors x 2 protocols = 4 messages
        assert len(published) == 4

        # Verify topics use flat legacy format (not ISA-95 hierarchy)
        topics = [t for t, _ in published]
        expected_legacy_topics = [
            "legacy/PUMP-001/modbus/temperature",
            "legacy/PUMP-001/opcua/temperature",
            "legacy/PUMP-001/modbus/pressure",
            "legacy/PUMP-001/opcua/pressure",
        ]
        assert sorted(topics) == sorted(expected_legacy_topics)

    @pytest.mark.asyncio
    async def test_legacy_payload_contains_protocol_address(
        self, topology_tree, validator, mock_mqtt
    ):
        mqtt, published = mock_mqtt
        simulator = LegacyProtocolSimulator(
            topology=topology_tree,
            validator=validator,
            mqtt=mqtt,
        )
        asset = topology_tree.find_asset("PUMP-001")

        sensor_readings = {
            "temperature": {"value": 45.2, "unit": "°C"},
        }

        await simulator.publish_legacy_readings(asset, sensor_readings)

        assert len(published) == 2

        # Find the Modbus payload
        modbus_payload = dict(published)[
            "legacy/PUMP-001/modbus/temperature"
        ]
        assert modbus_payload["protocol"] == "modbus_tcp"
        assert modbus_payload["protocol_address"]["modbus"]["register"] >= MODBUS_REGISTER_BASE
        assert modbus_payload["protocol_address"]["modbus"]["unit_id"] >= 1
        assert modbus_payload["protocol_address"]["modbus"]["function_code"] == 4
        assert modbus_payload["value"] == 45.2

        # Find the OPC-UA payload
        opcua_payload = dict(published)[
            "legacy/PUMP-001/opcua/temperature"
        ]
        assert opcua_payload["protocol"] == "opc_ua"
        assert opcua_payload["protocol_address"]["opc_ua"]["node_id"] == "ns=2;s=PUMP-001/temperature"
        assert opcua_payload["value"] == 45.2

    @pytest.mark.asyncio
    async def test_legacy_payload_validates_against_schema(
        self, topology_tree, validator, mock_mqtt
    ):
        mqtt, published = mock_mqtt
        simulator = LegacyProtocolSimulator(
            topology=topology_tree,
            validator=validator,
            mqtt=mqtt,
        )
        asset = topology_tree.find_asset("PUMP-001")

        sensor_readings = {
            "temperature": {"value": 45.2, "unit": "°C"},
            "pressure": {"value": 6.1, "unit": "bar"},
            "speed": {"value": 1750.0, "unit": "RPM"},
        }

        await simulator.publish_legacy_readings(asset, sensor_readings)

        # All published payloads should validate against legacy schema
        for topic, payload in published:
            errors = validator.validate_payload("legacy", payload)
            assert errors == [], f"Legacy payload validation failed for {topic}: {errors}"

    @pytest.mark.asyncio
    async def test_legacy_payload_contains_gateway_metadata(
        self, topology_tree, validator, mock_mqtt
    ):
        mqtt, published = mock_mqtt
        simulator = LegacyProtocolSimulator(
            topology=topology_tree,
            validator=validator,
            mqtt=mqtt,
        )
        asset = topology_tree.find_asset("PUMP-001")

        sensor_readings = {
            "temperature": {"value": 45.2, "unit": "°C"},
        }

        await simulator.publish_legacy_readings(asset, sensor_readings)

        for topic, payload in published:
            assert "gateway" in payload["metadata"]
            assert "read_timestamp" in payload["metadata"]
            assert "bridge_timestamp" in payload["metadata"]

        # Modbus uses a different gateway than OPC-UA
        modbus_gateway = dict(published)[
            "legacy/PUMP-001/modbus/temperature"
        ]["metadata"]["gateway"]
        opcua_gateway = dict(published)[
            "legacy/PUMP-001/opcua/temperature"
        ]["metadata"]["gateway"]
        assert "modbus" in modbus_gateway
        assert "opcua" in opcua_gateway


class TestLegacyTopicResolution:
    """Tests for legacy topic resolution in TopologyTree."""

    @pytest.fixture
    def topology_tree(self):
        """Create a TopologyTree from the sample YAML."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(SAMPLE_TOPOLOGY_YAML)
            temp_path = f.name

        try:
            tree = load_topology(path=temp_path)
            yield tree
        finally:
            os.unlink(temp_path)

    def test_resolve_legacy_modbus_topic(self, topology_tree):
        topic = topology_tree.resolve_legacy_topic("PUMP-001", "temperature", protocol="modbus")
        assert topic == "legacy/PUMP-001/modbus/temperature"

    def test_resolve_legacy_opcua_topic(self, topology_tree):
        topic = topology_tree.resolve_legacy_topic("PUMP-001", "temperature", protocol="opcua")
        assert topic == "legacy/PUMP-001/opcua/temperature"

    def test_resolve_legacy_with_prefix(self, topology_tree, monkeypatch):
        """Legacy topics are flat — TOPIC_PREFIX does NOT apply to them."""
        monkeypatch.setenv("TOPIC_PREFIX", "UNSServer")
        topic = topology_tree.resolve_legacy_topic("PUMP-001", "temperature", protocol="modbus")
        assert topic == "legacy/PUMP-001/modbus/temperature"

    def test_resolve_legacy_with_custom_prefix(self, topology_tree, monkeypatch):
        """LEGACY_TOPIC_PREFIX env var controls the legacy topic prefix."""
        monkeypatch.setenv("LEGACY_TOPIC_PREFIX", "old-system")
        topic = topology_tree.resolve_legacy_topic("PUMP-001", "temperature", protocol="modbus")
        assert topic == "old-system/PUMP-001/modbus/temperature"

    def test_resolve_legacy_default_prefix(self, topology_tree, monkeypatch):
        """Default legacy prefix is 'legacy' when LEGACY_TOPIC_PREFIX is unset."""
        monkeypatch.delenv("LEGACY_TOPIC_PREFIX", raising=False)
        topic = topology_tree.resolve_legacy_topic("PUMP-001", "temperature", protocol="opcua")
        assert topic == "legacy/PUMP-001/opcua/temperature"
