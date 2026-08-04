# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Unit tests for the topology engine."""

from __future__ import annotations

import os
import tempfile
import pytest
import yaml
from src.engine.topology import (
    AssetNode, CellNode, LineNode, AreaNode, TopologyTree, load_topology,
)


# ---------- Data Class Tests ----------


class TestAssetNode:
    """Tests for the AssetNode dataclass."""

    def test_default_values(self):
        node = AssetNode(
            asset_id="PUMP-001",
            name="Main Pump",
            asset_type="CentrifugalPump",
            profile="centrifugal_pump",
            publish_interval_ms=1000,
        )
        assert node.asset_id == "PUMP-001"
        assert node.name == "Main Pump"
        assert node.asset_type == "CentrifugalPump"
        assert node.profile == "centrifugal_pump"
        assert node.publish_interval_ms == 1000
        assert node.metadata == {}
        assert node.enterprise == ""
        assert node.site == ""
        assert node.area == ""
        assert node.line == ""
        assert node.cell == ""

    def test_with_metadata(self):
        node = AssetNode(
            asset_id="PUMP-001",
            name="Main Pump",
            asset_type="CentrifugalPump",
            profile="centrifugal_pump",
            publish_interval_ms=1000,
            metadata={"manufacturer": "Grundfos", "model": "CR-45"},
        )
        assert node.metadata["manufacturer"] == "Grundfos"
        assert node.metadata["model"] == "CR-45"


class TestCellNode:
    """Tests for the CellNode dataclass."""

    def test_default_values(self):
        cell = CellNode(name="Cell-01")
        assert cell.name == "Cell-01"
        assert cell.assets == {}


class TestLineNode:
    """Tests for the LineNode dataclass."""

    def test_default_values(self):
        line = LineNode(name="Line-01")
        assert line.name == "Line-01"
        assert line.cells == {}


class TestAreaNode:
    """Tests for the AreaNode dataclass."""

    def test_default_values(self):
        area = AreaNode(name="Area-01")
        assert area.name == "Area-01"
        assert area.description == ""
        assert area.lines == {}


# ---------- TopologyTree Tests ----------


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
                  model: CR-45
                  location: Building A
              - id: MOTOR-001
                name: Drive Motor
                type: InductionMotor
                profile: induction_motor
                publish_interval_ms: 500
          - name: Cell-02
            assets:
              - id: FAN-001
                name: Cooling Fan
                type: AxialFan
                profile: axial_fan
                publish_interval_ms: 2000
"""


@pytest.fixture
def topology_tree():
    """Create a TopologyTree from the sample YAML."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(SAMPLE_TOPOLOGY_YAML)
        temp_path = f.name

    try:
        tree = load_topology(path=temp_path)
        yield tree
    finally:
        os.unlink(temp_path)


class TestTopologyTree:
    """Tests for the TopologyTree class."""

    def test_enterprise_and_site(self, topology_tree):
        assert topology_tree.enterprise == "TestEnterprise"
        assert topology_tree.site == "TestSite"

    def test_area_count(self, topology_tree):
        assert len(topology_tree.areas) == 1
        assert "Area-01" in topology_tree.areas

    def test_area_description(self, topology_tree):
        area = topology_tree.areas["Area-01"]
        assert area.description == "Test area"

    def test_line_count(self, topology_tree):
        area = topology_tree.areas["Area-01"]
        assert len(area.lines) == 1
        assert "Line-01" in area.lines

    def test_cell_count(self, topology_tree):
        area = topology_tree.areas["Area-01"]
        line = area.lines["Line-01"]
        assert len(line.cells) == 2
        assert "Cell-01" in line.cells
        assert "Cell-02" in line.cells

    def test_asset_count(self, topology_tree):
        assert topology_tree.asset_count() == 3

    def test_get_all_assets(self, topology_tree):
        assets = topology_tree.get_all_assets()
        assert len(assets) == 3
        asset_ids = [a.asset_id for a in assets]
        assert "PUMP-001" in asset_ids
        assert "MOTOR-001" in asset_ids
        assert "FAN-001" in asset_ids

    def test_find_asset_exists(self, topology_tree):
        asset = topology_tree.find_asset("PUMP-001")
        assert asset is not None
        assert asset.name == "Main Pump"
        assert asset.asset_type == "CentrifugalPump"
        assert asset.profile == "centrifugal_pump"
        assert asset.publish_interval_ms == 1000
        assert asset.enterprise == "TestEnterprise"
        assert asset.site == "TestSite"
        assert asset.area == "Area-01"
        assert asset.line == "Line-01"
        assert asset.cell == "Cell-01"

    def test_find_asset_not_found(self, topology_tree):
        asset = topology_tree.find_asset("NONEXISTENT")
        assert asset is None

    def test_resolve_topic_state(self, topology_tree):
        topic = topology_tree.resolve_topic("PUMP-001", "state")
        assert topic == "TestEnterprise/TestSite/Area-01/Line-01/Cell-01/PUMP-001/state"

    def test_resolve_topic_edge(self, topology_tree):
        topic = topology_tree.resolve_topic("PUMP-001", "edge", sensor_name="temperature")
        assert topic == "TestEnterprise/TestSite/Area-01/Line-01/Cell-01/PUMP-001/edge/temperature"

    def test_resolve_topic_edge_without_sensor(self, topology_tree):
        topic = topology_tree.resolve_topic("PUMP-001", "edge")
        assert topic == "TestEnterprise/TestSite/Area-01/Line-01/Cell-01/PUMP-001/edge"

    def test_resolve_topic_alert(self, topology_tree):
        topic = topology_tree.resolve_topic("PUMP-001", "alert")
        assert topic == "TestEnterprise/TestSite/Area-01/Line-01/Cell-01/PUMP-001/alert"

    def test_resolve_topic_asset(self, topology_tree):
        topic = topology_tree.resolve_topic("PUMP-001", "asset")
        assert topic == "TestEnterprise/TestSite/Area-01/Line-01/Cell-01/PUMP-001/asset"

    def test_resolve_topic_fan_hierarchy(self, topology_tree):
        """Assets in different cells should resolve to their own hierarchy path."""
        topic = topology_tree.resolve_topic("FAN-001", "edge", sensor_name="speed")
        assert topic == "TestEnterprise/TestSite/Area-01/Line-01/Cell-02/FAN-001/edge/speed"

    def test_resolve_topic_with_prefix(self, topology_tree, monkeypatch):
        """When TOPIC_PREFIX is set, it is prepended to the full hierarchy."""
        monkeypatch.setenv("TOPIC_PREFIX", "UNSServer")
        topic = topology_tree.resolve_topic("PUMP-001", "state")
        assert topic == "UNSServer/TestEnterprise/TestSite/Area-01/Line-01/Cell-01/PUMP-001/state"

    def test_resolve_topic_unknown_asset(self, topology_tree):
        topic = topology_tree.resolve_topic("UNKNOWN", "state")
        assert topic is None

    def test_asset_hierarchy_fields(self, topology_tree):
        """Each asset should have its hierarchy context filled."""
        for asset in topology_tree.get_all_assets():
            assert asset.enterprise == "TestEnterprise"
            assert asset.site == "TestSite"
            assert asset.area == "Area-01"
            assert asset.line == "Line-01"

    def test_asset_metadata_preserved(self, topology_tree):
        asset = topology_tree.find_asset("PUMP-001")
        assert asset.metadata["manufacturer"] == "Grundfos"
        assert asset.metadata["model"] == "CR-45"
        assert asset.metadata["location"] == "Building A"


# ---------- load_topology Tests ----------


class TestLoadTopology:
    """Tests for the load_topology function."""

    def test_load_raises_on_missing_file(self):
        with pytest.raises(FileNotFoundError):
            load_topology(path="/nonexistent/path.yaml")

    def test_load_with_invalid_yaml(self):
        """Should raise a YAML parsing error for invalid content."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("invalid: yaml: [broken")
            temp_path = f.name

        try:
            with pytest.raises(yaml.YAMLError):
                load_topology(path=temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_empty_topology(self):
        """Should handle a topology with no areas."""
        empty_yaml = """
enterprise: EmptyEnterprise
site: EmptySite
areas: []
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(empty_yaml)
            temp_path = f.name

        try:
            tree = load_topology(path=temp_path)
            assert tree.asset_count() == 0
            assert len(tree.areas) == 0
        finally:
            os.unlink(temp_path)