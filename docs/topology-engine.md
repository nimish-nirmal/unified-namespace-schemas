# Topology Engine

**File:** `src/engine/topology.py`

The Topology Engine loads the ISA-95 enterprise hierarchy from YAML and constructs an in-memory tree structure for topic resolution.

---

## Overview

```python
from src.engine.topology import load_topology, TopologyTree, AssetNode

# Load topology from YAML
tree = load_topology()  # Uses default path: config/plant_topology.yaml

# Access all assets
for asset in tree.get_all_assets():
    print(asset.asset_id, asset.name, asset.profile)

# Resolve MQTT topic for an asset
topic = tree.resolve_topic("PUMP-101", "edge", sensor_name="temperature")
# Returns: "Plant/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature"
```

---

## Data Structures

### AssetNode

Represents a single industrial asset (leaf node).

```python
@dataclass
class AssetNode:
    asset_id: str              # Unique ID (e.g., "PUMP-101")
    name: str                  # Human-readable name
    asset_type: str            # Asset classification
    profile: str               # Physics profile name
    publish_interval_ms: int   # Telemetry frequency
    metadata: Dict[str, Any]   # Manufacturer, model, location
    enterprise: str            # Enterprise name (from YAML)
    site: str                  # Site name (from YAML)
    area: str                  # Area name (from YAML)
    line: str                  # Line name (from YAML)
    cell: str                  # Cell name (from YAML)
```

### CellNode, LineNode, AreaNode, TopologyTree

Hierarchical containers for assets:

```python
@dataclass
class CellNode:
    name: str
    assets: Dict[str, AssetNode]

@dataclass
class LineNode:
    name: str
    cells: Dict[str, CellNode]

@dataclass
class AreaNode:
    name: str
    description: str
    lines: Dict[str, LineNode]

@dataclass
class TopologyTree:
    enterprise: str
    site: str
    areas: Dict[str, AreaNode]
```

---

## Key Methods

### `load_topology(path=None) -> TopologyTree`

Load and parse the plant topology YAML.

```python
tree = load_topology()  # Default: config/plant_topology.yaml
tree = load_topology(path="config/plant_topology_plant02.yaml")  # Custom path
```

**Returns:** Populated `TopologyTree` instance.

**Raises:** `FileNotFoundError` if YAML file doesn't exist.

---

### `TopologyTree.get_all_assets() -> List[AssetNode]`

Return a flat list of all assets in the tree.

```python
assets = tree.get_all_assets()
print(f"Total assets: {len(assets)}")
```

---

### `TopologyTree.find_asset(asset_id) -> Optional[AssetNode]`

Locate an asset by ID across the entire tree.

```python
asset = tree.find_asset("PUMP-101")
if asset:
    print(f"Found: {asset.name} in {asset.area}/{asset.line}/{asset.cell}")
```

---

### `TopologyTree.resolve_topic(asset_id, message_type, sensor_name=None) -> Optional[str]`

Resolve the full MQTT topic string for an asset.

```python
# Asset birth certificate
topic = tree.resolve_topic("PUMP-101", "asset")
# Returns: "Plant/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/asset"

# State transition
topic = tree.resolve_topic("PUMP-101", "state")
# Returns: "Plant/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/state"

# Edge telemetry with sensor name
topic = tree.resolve_topic("PUMP-101", "edge", sensor_name="temperature")
# Returns: "Plant/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature"
```

**Topic Format:**
```
{prefix}/{site}/{area}/{line}/{cell}/{asset_id}/{message_type}[/{sensor_name}]
```

Where `prefix` is:
- `TOPIC_PREFIX` environment variable if set
- Otherwise, the `enterprise` field from YAML

---

### `TopologyTree.asset_count() -> int`

Return total number of assets in the tree.

```python
count = tree.asset_count()
print(f"Total assets: {count}")  # e.g., "Total assets: 22"
```

---

## YAML Format

**File:** `config/plant_topology.yaml`

```yaml
version: "1.0"
enterprise: ABC
site: Plant-01

areas:
  - name: Utilities
    description: "Facility infrastructure"
    lines:
      - name: CoolingSystem
        cells:
          - name: PumpStation-A
            assets:
              - id: PUMP-101
                name: "Primary Cooling Water Pump 1"
                type: CentrifugalPump
                profile: centrifugal_pump_high_flow
                publish_interval_ms: 1000
                metadata:
                  manufacturer: "Grundfos"
                  model: "CR45-4"
                  location: "Building A - Bay 2"
```

### Hierarchy

```mermaid
graph BT
    ENTERPRISE[Enterprise: ABC]
    SITE[Site: Plant-01]
    AREA[Area: Utilities]
    LINE[Line: CoolingSystem]
    CELL[Cell: PumpStation-A]
    ASSET[Asset: PUMP-101]
    
    ENTERPRISE --> SITE
    SITE --> AREA
    AREA --> LINE
    LINE --> CELL
    CELL --> ASSET
```

---

## Topic Prefix

The first segment of every MQTT topic is controlled by `TOPIC_PREFIX`:

```bash
# .env
TOPIC_PREFIX=UnifiedNamespace
```

```python
# Resulting topic
topic = tree.resolve_topic("PUMP-101", "edge", sensor_name="temperature")
# Returns: "UnifiedNamespace/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature"
```

If `TOPIC_PREFIX` is not set, falls back to the `enterprise` field from YAML.

---

## Error Handling

```python
# Asset not found
topic = tree.resolve_topic("INVALID-ID", "edge")
# Returns: None (logs warning)

# Invalid YAML
try:
    tree = load_topology(path="invalid.yaml")
except FileNotFoundError:
    print("Topology file not found")
```

---

## Performance

- **Load time:** ~10ms for 22 assets
- **Memory:** ~5KB per 100 assets
- **Topic resolution:** O(1) average (dict lookup)

---

## Extending the Topology

### Adding a New Asset

Edit `config/plant_topology.yaml`:

```yaml
assets:
  - id: PUMP-103
    name: "New Pump"
    type: CentrifugalPump
    profile: centrifugal_pump_high_flow
    publish_interval_ms: 1000
    metadata:
      manufacturer: "Grundfos"
      model: "CR45-4"
      location: "Building A - Bay 3"
```

### Adding a New Area/Line/Cell

```yaml
areas:
  - name: NewArea
    description: "New area description"
    lines:
      - name: NewLine
        cells:
          - name: NewCell
            assets:
              - id: ASSET-001
                name: "New Asset"
                type: CentrifugalPump
                profile: centrifugal_pump_high_flow
                publish_interval_ms: 1000
```

---

## Troubleshooting

**Issue:** Asset not found in topic resolution  
**Fix:** Verify `id` field in YAML matches exactly (case-sensitive)

**Issue:** Topics have wrong prefix  
**Fix:** Check `TOPIC_PREFIX` env var or `enterprise` field in YAML

**Issue:** YAML parse error  
**Fix:** Validate YAML syntax with `python3 -c "import yaml; yaml.safe_load(open('config/plant_topology.yaml'))"`