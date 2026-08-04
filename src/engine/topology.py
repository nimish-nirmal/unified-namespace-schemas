# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Topology tree builder for ISA-95 hierarchical asset structures.

Loads plant_topology.yaml and recursively constructs an in-memory Node Tree
that resolves full UNS topic strings for any given asset.
"""

# <===> System Libraries <===> #
from __future__ import annotations
import os
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# <===> Application Libraries <===> #
import yaml

logger = logging.getLogger(__name__)

CONFIG_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "config")
DEFAULT_TOPOLOGY_PATH = os.path.join(CONFIG_DIR, "plant_topology.yaml")

def get_topic_prefix() -> str:
    """Return the configured UNS topic prefix.

    Reads the TOPIC_PREFIX environment variable at call time (e.g., "UNSServer").
    Returns an empty string if not set, in which case the enterprise name from
    the YAML topology config is used as the prefix.
    """
    return os.environ.get("TOPIC_PREFIX", "").strip()


def get_legacy_topic_prefix() -> str:
    """Return the configured legacy topic prefix.

    Reads the LEGACY_TOPIC_PREFIX environment variable at call time.
    Defaults to "legacy" if not set.
    """
    return os.environ.get("LEGACY_TOPIC_PREFIX", "legacy").strip() or "legacy"


@dataclass
class AssetNode:
    """Leaf node representing a single industrial asset."""

    asset_id: str
    name: str
    asset_type: str
    profile: str
    publish_interval_ms: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    # Contextual hierarchy filled after tree construction
    enterprise: str = ""
    site: str = ""
    area: str = ""
    line: str = ""
    cell: str = ""


@dataclass
class CellNode:
    """Cell-level node containing assets."""

    name: str
    assets: Dict[str, AssetNode] = field(default_factory=dict)


@dataclass
class LineNode:
    """Line-level node containing cells."""

    name: str
    cells: Dict[str, CellNode] = field(default_factory=dict)


@dataclass
class AreaNode:
    """Area-level node containing lines."""

    name: str
    description: str = ""
    lines: Dict[str, LineNode] = field(default_factory=dict)


@dataclass
class TopologyTree:
    """Root topology tree representing the full ISA-95 hierarchy."""

    enterprise: str = ""
    site: str = ""
    areas: Dict[str, AreaNode] = field(default_factory=dict)

    def resolve_topic(
        self,
        asset_id: str,
        message_type: str,
        sensor_name: Optional[str] = None,
    ) -> Optional[str]:
        """Resolve the full UNS topic string for a given asset.

        Format: {prefix}/{enterprise}/{site}/{area}/{line}/{cell}/{asset}/{messageType}[/{sensor_name}]

        The prefix is set via the TOPIC_PREFIX environment variable (e.g., "UNSServer").
        If TOPIC_PREFIX is unset/empty, the enterprise name from the YAML config is used.
        The full ISA-95 hierarchy (area/line/cell) from the asset's placement in the
        topology tree is always included so topics follow the configured topology.
        """
        asset = self.find_asset(asset_id)
        if asset is None:
            logger.warning("Asset %s not found in topology tree", asset_id)
            return None

        # Topic structure: {prefix}/{enterprise}/{site}/{area}/{line}/{cell}/{asset_id}/{message_type}[/{sensor_name}]
        # Follows the ISA-95 hierarchy exactly as configured in the topology YAML.
        prefix = get_topic_prefix()
        if prefix:
            parts = [
                prefix,
                asset.enterprise,
                asset.site,
                asset.area,
                asset.line,
                asset.cell,
                asset.asset_id,
                message_type,
            ]
        else:
            # No TOPIC_PREFIX: enterprise from YAML is the first (prefix) segment.
            parts = [
                asset.enterprise,
                asset.site,
                asset.area,
                asset.line,
                asset.cell,
                asset.asset_id,
                message_type,
            ]
        if sensor_name and message_type == "edge":
            parts.append(sensor_name)

        return "/".join(parts)

    def resolve_legacy_topic(
        self,
        asset_id: str,
        sensor_name: str,
        protocol: str = "modbus",
    ) -> Optional[str]:
        """Resolve a flat legacy protocol topic for an asset sensor.

        Legacy topics do NOT follow the ISA-95 hierarchy. They use a flat
        format: legacy/{asset_id}/{protocol}/{sensor_name}

        This matches the uns-sentinel-explorer's classification where topics
        starting with 'legacy/' are classified as 'legacy' (non-ISA-95).

        Args:
            asset_id: The asset identifier.
            sensor_name: The sensor name (e.g., 'temperature').
            protocol: The legacy protocol ('modbus' or 'opcua').

        Returns:
            Flat legacy topic string, or None if asset not found.
        """
        asset = self.find_asset(asset_id)
        if asset is None:
            logger.warning("Asset %s not found in topology tree", asset_id)
            return None

        prefix = get_legacy_topic_prefix()
        return f"{prefix}/{asset_id}/{protocol}/{sensor_name}"

    def find_asset(self, asset_id: str) -> Optional[AssetNode]:
        """Locate an asset by its ID across the entire tree."""
        for area in self.areas.values():
            for line in area.lines.values():
                for cell in line.cells.values():
                    if asset_id in cell.assets:
                        return cell.assets[asset_id]
        return None

    def get_all_assets(self) -> List[AssetNode]:
        """Return a flat list of every asset in the tree."""
        assets: List[AssetNode] = []
        for area in self.areas.values():
            for line in area.lines.values():
                for cell in line.cells.values():
                    assets.extend(cell.assets.values())
        return assets

    def asset_count(self) -> int:
        """Return total number of assets."""
        return len(self.get_all_assets())


def load_topology(path: Optional[str] = None) -> TopologyTree:
    """Load and parse the plant topology YAML into a TopologyTree instance.

    Args:
        path: Path to plant_topology.yaml. If None, uses default location.

    Returns:
        Populated TopologyTree with full hierarchy.
    """
    resolved_path = path or DEFAULT_TOPOLOGY_PATH

    if not os.path.exists(resolved_path):
        logger.error("Topology file not found: %s", resolved_path)
        raise FileNotFoundError(f"Topology file not found: {resolved_path}")

    with open(resolved_path, "r") as fh:
        data = yaml.safe_load(fh)

    enterprise: str = data.get("enterprise", "UnknownEnterprise")
    site: str = data.get("site", "UnknownSite")

    tree = TopologyTree(enterprise=enterprise, site=site)

    for area_cfg in data.get("areas", []):
        area_name = area_cfg["name"]
        area = AreaNode(name=area_name, description=area_cfg.get("description", ""))

        for line_cfg in area_cfg.get("lines", []):
            line_name = line_cfg["name"]
            line = LineNode(name=line_name)

            for cell_cfg in line_cfg.get("cells", []):
                cell_name = cell_cfg["name"]
                cell = CellNode(name=cell_name)

                for asset_cfg in cell_cfg.get("assets", []):
                    asset = AssetNode(
                        asset_id=asset_cfg["id"],
                        name=asset_cfg.get("name", ""),
                        asset_type=asset_cfg.get("type", ""),
                        profile=asset_cfg.get("profile", ""),
                        publish_interval_ms=asset_cfg.get("publish_interval_ms", 1000),
                        metadata=asset_cfg.get("metadata", {}),
                        enterprise=enterprise,
                        site=site,
                        area=area_name,
                        line=line_name,
                        cell=cell_name,
                    )
                    cell.assets[asset.asset_id] = asset

                line.cells[cell_name] = cell

            area.lines[line_name] = line

        tree.areas[area_name] = area

    logger.info(
        "Topology loaded: enterprise=%s site=%s areas=%d assets=%d",
        enterprise, site, len(tree.areas), tree.asset_count(),
    )
    return tree