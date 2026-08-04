# Configuration Guide

This guide covers all configuration options for the UNS Telemetry Simulator, including YAML configs, environment variables, and multi-plant setups.

---

## Table of Contents

1. [Environment Variables](#environment-variables)
2. [Plant Topology (`plant_topology.yaml`)](#plant-topology)
3. [Physics Profiles (`physics_profiles.yaml`)](#physics-profiles)
4. [JSON Schemas (`schemas/`)](#json-schemas)
5. [Multi-Plant Configuration](#multi-plant-configuration)
6. [Configuration Validation](#configuration-validation)

---

## Environment Variables

Create a `.env` file in the project root (or set these in your shell):

### MQTT Broker Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `MQTT_HOST` | `localhost` | MQTT broker hostname or IP |
| `MQTT_PORT` | `1883` | MQTT broker port |
| `MQTT_USER` | `""` | MQTT username (leave empty for no auth) |
| `MQTT_PASSWORD` | `""` | MQTT password |
| `MQTT_QOS` | `1` | Quality of Service (0 or 1) |
| `MQTT_CLIENT_ID` | `uns-simulator` | Unique client identifier |
| `MQTT_KEEPALIVE` | `60` | Keepalive interval in seconds |
| `MQTT_RETAIN` | `false` | Set to `true` to publish all messages with MQTT retain flag |
| `TOPIC_PREFIX` | `Plant` | First segment of all ISA-95 MQTT topics |
| `LEGACY_TOPIC_PREFIX` | `legacy` | Prefix for flat legacy protocol topics (Modbus TCP, OPC-UA) |

### REST API Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `API_HOST` | `0.0.0.0` | API bind address |
| `API_PORT` | `8000` | API listen port |

### Logging Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `LOG_LEVEL` | `INFO` | Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR` |

### Simulation Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `SIM_TICK_INTERVAL` | `1.0` | Physics engine tick interval in seconds |
| `START_DELAY_SECONDS` | `3.0` | Auto-start delay (STARTING → RUNNING) |

### Advanced Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `CONFIG_PATH` | `config/plant_topology.yaml` | Path to plant topology YAML |
| `PROFILES_PATH` | `config/physics_profiles.yaml` | Path to physics profiles YAML |
| `SCHEMAS_DIR` | `schemas/` | Path to JSON Schema directory |

---

## Plant Topology

**File:** `config/plant_topology.yaml`

Defines the ISA-95 enterprise hierarchy, assets, and their properties.

### Structure

```yaml
version: "1.0"
enterprise: ABC           # Enterprise name (used as topic prefix fallback)
site: Plant-01            # Site name

areas:                    # List of areas (e.g., Utilities, Packaging)
  - name: Utilities
    description: "Facility infrastructure"
    lines:                # List of production lines
      - name: CoolingSystem
        cells:            # List of cells/workstations
          - name: PumpStation-A
            assets:       # List of assets in this cell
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

### Asset Properties

| Property | Required | Description |
|----------|----------|-------------|
| `id` | Yes | Unique asset identifier (e.g., `PUMP-101`) |
| `name` | Yes | Human-readable name |
| `type` | Yes | Asset classification (e.g., `CentrifugalPump`) |
| `profile` | Yes | Physics profile name from `physics_profiles.yaml` |
| `publish_interval_ms` | Yes | Telemetry publish frequency in milliseconds |
| `metadata` | No | Arbitrary key-value pairs (manufacturer, model, location) |

### Supported Asset Types

- `CentrifugalPump` — Cooling water pumps
- `ScrewCompressor` — Rotary screw air compressors
- `AirDryer` — Refrigerated air dryers
- `SteamBoiler` — High-pressure steam boilers
- `RotaryFiller` — Rotary liquid filling machines
- `LinearFiller` — Linear filling machines
- `Labeler` — High-speed labeling machines
- `Capper` — Rotary capping machines
- `Cartoner` — Horizontal cartoning machines
- `IndustrialRobot` — 6-axis robotic arms
- `LaserWelder` — Laser welding stations
- `BeltConveyor` — Belt conveyor systems
- `VisionSystem` — Machine vision inspection systems
- `StackerCrane` — Automated stacker cranes
- `PalletWrapper` — Automatic pallet wrapping machines

---

## Physics Profiles

**File:** `config/physics_profiles.yaml`

Defines simulation behavior for each asset type, including thermal dynamics, sensor noise, and operating limits.

### Structure

```yaml
profiles:
  centrifugal_pump_high_flow:
    description: "High-flow cooling water pump simulation profile"
    baseline:
      rpm: 1750
      flow_rate_m3h: 45.0
      ambient_temp_c: 22.0
    operating_limits:
      max_rpm: 2200
      max_temp_c: 85.0
      warning_temp_c: 75.0
      max_vibration_mms: 10.0
      warning_vibration_mms: 4.5
    thermal:
      heat_buildup_rate: 0.05
      cool_down_rate: 0.02
      target_operating_temp_c: 62.0
    sensors:
      - name: temperature
        unit: "°C"
        noise_std_dev: 0.15
      - name: vibration
        unit: "mm/s"
        noise_std_dev: 0.05
      - name: pressure
        unit: "bar"
        baseline: 6.2
        noise_std_dev: 0.08
```

### Profile Properties

| Property | Description |
|----------|-------------|
| `baseline` | Nominal operating values (RPM, temperature, etc.) |
| `operating_limits` | Safety thresholds for temperature, vibration, RPM |
| `thermal` | Heat buildup/cool-down rates and target temperature |
| `sensors` | List of simulated sensor channels with noise parameters |

### Sensor Properties

| Property | Required | Description |
|----------|----------|-------------|
| `name` | Yes | Sensor name (e.g., `temperature`, `vibration`) |
| `unit` | Yes | Engineering unit (e.g., `°C`, `mm/s`, `bar`) |
| `noise_std_dev` | Yes | Standard deviation for Gaussian noise |
| `baseline` | No | Default value if not computed from physics |

### Thermal Dynamics

- **Heat buildup:** Exponential approach to `target_operating_temp_c` when running
- **Cool down:** Exponential approach to `ambient_temp_c` when stopped
- **Formula:** `temp += (target - current) * rate * dt`

---

## JSON Schemas

**Directory:** `schemas/`

All schemas use [Draft 2020-12](https://json-schema.org/draft/2020-12/schema).

### Available Schemas

| Schema | File | Description |
|--------|------|-------------|
| `asset` | `asset.json` | Asset birth certificate (static metadata) |
| `state` | `state.json` | Operational state transition event |
| `edge` | `edge.json` | Per-sensor telemetry reading |
| `alert` | `alert.json` | Alert and fault notification |

### Schema Validation

All payloads are validated before publishing. Validation errors are logged but do not interrupt the simulation loop.

```python
from src.formatters.validator import SchemaValidator

validator = SchemaValidator()
errors = validator.validate_payload("edge", payload)
if errors:
    logger.warning("Validation failed: %s", errors)
```

---

## Multi-Plant Configuration

See [Adding Multiple Plants](multi-plant.md) for detailed instructions.

### Quick Start: Two Plants

**1. Create Plant-02 topology:**
```bash
cp config/plant_topology.yaml config/plant_topology_plant02.yaml
# Edit plant_topology_plant02.yaml with Plant-02 assets
```

**2. Run Plant-01:**
```bash
python -m src.main
```

**3. Run Plant-02:**
```bash
TOPIC_PREFIX=ABC/Plant-02 \
CONFIG_PATH=config/plant_topology_plant02.yaml \
API_PORT=8001 \
python -m src.main
```

---

## Configuration Validation

### Validate YAML Syntax

```bash
python3 -c "
import yaml
for f in ['config/plant_topology.yaml', 'config/physics_profiles.yaml']:
    with open(f) as fh:
        data = yaml.safe_load(fh)
    print(f'OK: {f}')
"
```

### Validate JSON Schemas

```bash
python3 -c "
import json
from jsonschema import Draft202012Validator
for f in ['asset.json', 'state.json', 'edge.json', 'alert.json']:
    with open(f'schemas/{f}') as fh:
        schema = json.load(fh)
    Draft202012Validator.check_schema(schema)
    print(f'OK: {f}')
"
```

### Test Configuration Load

```bash
python3 -c "
from src.engine.topology import load_topology
from src.engine.physics import load_physics_profiles

tree = load_topology()
print(f'Assets: {tree.asset_count()}')

profiles = load_physics_profiles()
print(f'Profiles: {len(profiles)}')
"
```

---

## Best Practices

1. **Version control configs** — Commit `plant_topology.yaml` and `physics_profiles.yaml` to Git
2. **Use `.env` for secrets** — Never commit MQTT credentials
3. **Validate before deploy** — Run validation commands above in CI/CD
4. **Document asset metadata** — Include manufacturer, model, and location for all assets
5. **Test physics profiles** — Verify sensor values are realistic before production use
6. **Use descriptive asset IDs** — Follow naming convention: `TYPE-NNN` (e.g., `PUMP-101`, `FILLER-01`)

---

## Troubleshooting

**Issue:** Assets not appearing in MQTT topics  
**Fix:** Verify `plant_topology.yaml` syntax and asset `id` fields are unique

**Issue:** Physics values out of range  
**Fix:** Check `operating_limits` in `physics_profiles.yaml` and adjust `baseline` values

**Issue:** Schema validation errors  
**Fix:** Compare payload against schema definition in `schemas/` directory

**Issue:** `.env` file not loading  
**Fix:** Install `python-dotenv` (`pip install python-dotenv`) and ensure `.env` is in project root