# Topic Hierarchy

This document describes the MQTT topic structure, naming conventions, and message routing in the UNS Telemetry Simulator.

---

## Topic Structure

All MQTT topics follow the Unified Namespace (UNS) hierarchical format:

```
{prefix}/{enterprise}/{site}/{area}/{line}/{cell}/{asset_id}/{message_type}[/{sensor_name}]
```

### Example Topics

```
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/asset
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/state
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/vibration
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/alert
legacy/PUMP-101/modbus/temperature
legacy/PUMP-101/opcua/temperature
```

---

## Topic Segments

### 1. Prefix (`{prefix}`)

**Source:** `TOPIC_PREFIX` environment variable or `enterprise` field from YAML

**Purpose:** Namespace isolation for multi-plant deployments

**Examples:**
- `ABC` — Single enterprise
- `ABC/Plant-01` — Specific plant
- `UnifiedNamespace` — Custom namespace

**Configuration:**
```bash
# .env
TOPIC_PREFIX=ABC
```

```yaml
# plant_topology.yaml
enterprise: ABC
```

**Fallback:** If `TOPIC_PREFIX` is not set, uses `enterprise` field from YAML.

---

### 2. Enterprise (`{enterprise}`)

**Source:** `enterprise` field in `plant_topology.yaml`

**Purpose:** Top-level organizational unit

**Example:** `ABC`

**Best Practice:** Use company or organization name

---

### 3. Site (`{site}`)

**Source:** `site` field in `plant_topology.yaml`

**Purpose:** Physical location or facility

**Example:** `Plant-01`

**Best Practice:** Use descriptive names like `Plant-01`, `Plant-02`, `HQ`, `Warehouse`

---

### 4. Area (`{area}`)

**Source:** `areas[].name` in `plant_topology.yaml`

**Purpose:** Functional area within the site

**Examples:**
- `Utilities`
- `Packaging`
- `Assembly`
- `Warehouse`

**Best Practice:** Use functional names that group related production lines

---

### 5. Line (`{line}`)

**Source:** `areas[].lines[].name` in `plant_topology.yaml`

**Purpose:** Production line or system within an area

**Examples:**
- `CoolingSystem`
- `BottlingLine-1`
- `AssemblyLine-1`
- `ASRS`

**Best Practice:** Use descriptive names for production systems

---

### 6. Cell (`{cell}`)

**Source:** `areas[].lines[].cells[].name` in `plant_topology.yaml`

**Purpose:** Workstation or cell within a production line

**Examples:**
- `PumpStation-A`
- `FillingCell`
- `RoboticCell`
- `StorageAisle-1`

**Best Practice:** Use location-based names (Bay, Cell, Station, Aisle)

---

### 7. Asset ID (`{asset_id}`)

**Source:** `areas[].lines[].cells[].assets[].id` in `plant_topology.yaml`

**Purpose:** Unique identifier for the industrial asset

**Examples:**
- `PUMP-101`
- `FILLER-01`
- `ROBOT-01`
- `BLR-001`

**Best Practice:** Follow naming convention: `TYPE-NNN` (e.g., `PUMP-101`, `COMP-001`)

---

### 8. Message Type (`{message_type}`)

**Values:** `asset`, `state`, `edge`, `alert`, `legacy`

**Purpose:** Classify the type of message

| Type | Description | Retained | Frequency |
|------|-------------|----------|-----------|
| `asset` | Asset birth certificate (metadata) | Yes | Once at startup |
| `state` | State transition event | No | On state change |
| `edge` | Sensor telemetry reading | No | Every tick (1Hz) |
| `alert` | Alert/fault notification | No | On threshold violation |
| `legacy` | Legacy protocol data (Modbus TCP, OPC-UA) — flat topics, not ISA-95 | No | Every tick (1Hz) |

---

### 9. Sensor Name (`{sensor_name}`)

**Source:** Sensor name from physics profile

**Purpose:** Identify specific sensor within an asset

**Examples:**
- `temperature`
- `vibration`
- `pressure`
- `speed`
- `fill_pressure`

**Only for:** `edge` message type

---

## Message Types in Detail

### Asset Birth Certificate (`asset`)

**Topic:** `{prefix}/{site}/{area}/{line}/{cell}/{asset_id}/asset`

**When:** Published once at startup

**Retained:** Yes (new subscribers immediately receive asset inventory)

**Payload Example:**
```json
{
  "timestamp": "2026-07-24T14:30:00Z",
  "asset_id": "PUMP-101",
  "name": "Primary Cooling Water Pump 1",
  "asset_type": "CentrifugalPump",
  "manufacturer": "Grundfos",
  "model": "CR45-4",
  "location": "Building A - Bay 2",
  "profile": "centrifugal_pump_high_flow",
  "publish_interval_ms": 1000,
  "metadata": {}
}
```

**Use Case:** Asset discovery and inventory management

---

### State Transition (`state`)

**Topic:** `{prefix}/{site}/{area}/{line}/{cell}/{asset_id}/state`

**When:** On every state change (STOPPED → STARTING → RUNNING → FAULT)

**Retained:** No

**Payload Example:**
```json
{
  "timestamp": "2026-07-24T14:30:00Z",
  "asset_id": "PUMP-101",
  "current_state": "RUNNING",
  "previous_state": "STARTING",
  "transition_trigger": "auto_start"
}
```

**Use Case:** Track asset operational status, trigger workflows on state changes

---

### Edge Telemetry (`edge`)

**Topic:** `{prefix}/{site}/{area}/{line}/{cell}/{asset_id}/edge/{sensor_name}`

**When:** Every tick (1Hz) for RUNNING assets

**Retained:** No

**Payload Example:**
```json
{
  "timestamp": "2026-07-24T14:30:00Z",
  "name": "temperature",
  "value": 62.3,
  "unit": "°C",
  "quality": "GOOD",
  "metadata": {
    "asset_id": "PUMP-101",
    "sensor_id": "PUMP-101/temperature",
    "fault_active": false
  }
}
```

**Use Case:** Real-time monitoring, SCADA integration, data historian ingestion

---

### Alert (`alert`)

**Topic:** `{prefix}/{site}/{area}/{line}/{cell}/{asset_id}/alert`

**When:** Threshold violation or fault injection

**Retained:** No

**Payload Example:**
```json
{
  "timestamp": "2026-07-24T14:30:00Z",
  "asset_id": "PUMP-101",
  "severity": 5,
  "alarm_code": "OVERHEAT_CRITICAL",
  "message": "Asset PUMP-101 temperature 85.3°C exceeds critical limit 85.0°C",
  "threshold_upper": 85.0,
  "current_value": 85.3
}
```

**Use Case:** Alarm management, maintenance scheduling, incident tracking

---

### Legacy Protocol Data (`legacy`)

**Topic:** `legacy/{asset_id}/{protocol}/{sensor_name}`

**When:** Every tick (1Hz) for RUNNING assets

**Retained:** No

**Protocols:** `modbus` (Modbus TCP registers), `opcua` (OPC-UA node IDs)

**Note:** Legacy topics are **flat** — they do NOT follow the ISA-95 hierarchy. They are classified as `legacy` (not `isa95`) by the uns-sentinel-explorer. The `TOPIC_PREFIX` does NOT apply to legacy topics.

**Payload Example (Modbus TCP):**
```json
{
  "timestamp": "2026-07-24T14:30:00Z",
  "asset_id": "PUMP-101",
  "protocol": "modbus_tcp",
  "sensor_name": "temperature",
  "value": 62.3,
  "unit": "°C",
  "quality": "GOOD",
  "protocol_address": {
    "modbus": {
      "unit_id": 34,
      "register": 40001,
      "function_code": 4,
      "data_type": "float32",
      "scale_factor": 10.0
    }
  },
  "metadata": {
    "gateway": "legacy-modbus-gateway-01",
    "read_timestamp": "2026-07-24T14:30:00Z",
    "bridge_timestamp": "2026-07-24T14:30:00Z"
  }
}
```

**Payload Example (OPC-UA):**
```json
{
  "timestamp": "2026-07-24T14:30:00Z",
  "asset_id": "PUMP-101",
  "protocol": "opc_ua",
  "sensor_name": "temperature",
  "value": 62.3,
  "unit": "°C",
  "quality": "GOOD",
  "protocol_address": {
    "opc_ua": {
      "namespace": 2,
      "node_id": "ns=2;s=PUMP-101/temperature",
      "data_type": "Double"
    }
  },
  "metadata": {
    "gateway": "legacy-opcua-server-01",
    "read_timestamp": "2026-07-24T14:30:00Z",
    "bridge_timestamp": "2026-07-24T14:30:00Z"
  }
}
```

**Use Case:** Legacy system integration, simulating data from PLCs, SCADA, MES/ERP systems bridged into UNS

---

## Topic Resolution

Topics are resolved dynamically by the Topology Engine:

```python
from src.engine.topology import load_topology

tree = load_topology()

# Asset birth certificate
topic = tree.resolve_topic("PUMP-101", "asset")
# Returns: "ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/asset"

# State transition
topic = tree.resolve_topic("PUMP-101", "state")
# Returns: "ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/state"

# Edge telemetry
topic = tree.resolve_topic("PUMP-101", "edge", sensor_name="temperature")
# Returns: "ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature"

# Alert
topic = tree.resolve_topic("PUMP-101", "alert")
# Returns: "ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/alert"

# Legacy Modbus TCP (flat topic, no ISA-95 hierarchy)
topic = tree.resolve_legacy_topic("PUMP-101", "temperature", protocol="modbus")
# Returns: "legacy/PUMP-101/modbus/temperature"

# Legacy OPC-UA (flat topic, no ISA-95 hierarchy)
topic = tree.resolve_legacy_topic("PUMP-101", "temperature", protocol="opcua")
# Returns: "legacy/PUMP-101/opcua/temperature"
```

---

## Wildcard Subscriptions

MQTT supports wildcards for subscribing to multiple topics:

### Single-Level Wildcard (`+`)

Match one topic level:

```bash
# Subscribe to all assets in PumpStation-A
mosquitto_sub -h localhost -t "ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/+/state" -v

# Subscribe to all temperature sensors
mosquitto_sub -h localhost -t "ABC/Plant-01/+/+/+/+/+/edge/temperature" -v
```

### Multi-Level Wildcard (`#`)

Match multiple topic levels:

```bash
# Subscribe to all messages for PUMP-101
mosquitto_sub -h localhost -t "ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/#" -v

# Subscribe to all messages in Plant-01
mosquitto_sub -h localhost -t "ABC/Plant-01/#" -v

# Subscribe to all edge telemetry
mosquitto_sub -h localhost -t "ABC/+/+/+/+/+/edge/#" -v
```

---

## Multi-Plant Topic Namespacing

When running multiple plants, use `TOPIC_PREFIX` to isolate topics:

### Plant-01

```bash
# .env
TOPIC_PREFIX=ABC/Plant-01
```

**Topics:**
```
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature
ABC/Plant-01/Packaging/BottlingLine-1/FillingCell/FILLER-01/edge/fill_pressure
```

### Plant-02

```bash
# .env
TOPIC_PREFIX=ABC/Plant-02
```

**Topics:**
```
ABC/Plant-02/Utilities/CoolingSystem/PumpStation-A/PUMP-201/edge/temperature
ABC/Plant-02/Packaging/BottlingLine-1/FillingCell/FILLER-02/edge/fill_pressure
```

### Subscription Examples

```bash
# Subscribe to all plants
mosquitto_sub -h localhost -t "ABC/+/#" -v

# Subscribe to specific plant
mosquitto_sub -h localhost -t "ABC/Plant-01/#" -v

# Subscribe to specific area across all plants
mosquitto_sub -h localhost -t "ABC/+/Utilities/#" -v
```

---

## Topic Best Practices

### 1. Use Consistent Naming

**Good:**
```
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature
```

**Bad:**
```
ABC/plant1/cooling/pump/temp
uns/PUMP-101/temperature
```

---

### 2. Avoid Special Characters

Use only alphanumeric characters, hyphens (`-`), and underscores (`_`):

**Good:** `PumpStation-A`, `PUMP-101`, `BottlingLine-1`  
**Bad:** `Pump Station A`, `PUMP_101`, `Bottling Line 1`

---

### 3. Use Hierarchical Grouping

Group related assets under common parent topics:

```
ABC/Plant-01/Utilities/CoolingSystem/...
ABC/Plant-01/Utilities/CompressedAir/...
ABC/Plant-01/Packaging/BottlingLine-1/...
```

---

### 4. Leverage Wildcards

Subscribe at the appropriate level:

```bash
# All assets in a cell
mosquitto_sub -h localhost -t "ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/+/edge/#" -v

# All edge telemetry in an area
mosquitto_sub -h localhost -t "ABC/Plant-01/Utilities/+/+/+/edge/#" -v
```

---

## Topic Validation

### Verify Topic Format

```python
from src.engine.topology import load_topology

tree = load_topology()

# Resolve topic for all assets
for asset in tree.get_all_assets():
    asset_topic = tree.resolve_topic(asset.asset_id, "asset")
    state_topic = tree.resolve_topic(asset.asset_id, "state")
    edge_topic = tree.resolve_topic(asset.asset_id, "edge", sensor_name="temperature")
    
    print(f"Asset: {asset.asset_id}")
    print(f"  Asset topic: {asset_topic}")
    print(f"  State topic: {state_topic}")
    print(f"  Edge topic: {edge_topic}")
```

### Test MQTT Subscription

```bash
# Subscribe to all topics
mosquitto_sub -h localhost -t "#" -v

# Expected output:
# ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/asset {"asset_id": "PUMP-101", ...}
# ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/state {"current_state": "RUNNING", ...}
# ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature {"value": 62.3, ...}
```

---

## Troubleshooting

**Issue:** Topics not appearing in MQTT broker  
**Fix:** Verify `plant_topology.yaml` syntax, check MQTT connection, ensure assets are initialized

**Issue:** Wrong topic prefix  
**Fix:** Check `TOPIC_PREFIX` environment variable, verify `enterprise` field in YAML

**Issue:** Topics colliding between plants  
**Fix:** Use unique `TOPIC_PREFIX` for each plant instance

**Issue:** Wildcard subscriptions not working  
**Fix:** Verify MQTT broker supports wildcards (most do), check topic level count matches wildcard pattern

**Issue:** Retained messages not received  
**Fix:** Ensure subscription is made after retained message is published, or use clean session flag