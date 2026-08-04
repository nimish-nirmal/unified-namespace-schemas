# Adding Multiple Plants

This guide explains how to run multiple plants (e.g., Plant-01, Plant-02) using the **same script**.

---

## Overview

**One script, two terminals, two plants.**

The simulator is designed to run **one plant per instance**. To run multiple plants:
1. Create a topology file for each plant
2. Run the same `python -m src.main` command in separate terminals
3. Pass `CONFIG_PATH` on the command line for Plant-02+

**Topic format:** `{prefix}/{enterprise}/{site}/{area}/{line}/{cell}/{asset_id}/{message_type}[/{sensor_name}]`
- Plant-01: `ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature`
- Plant-02: `ABC/Plant-02/Utilities/CoolingSystem/PumpStation-A/PUMP-201/edge/temperature`
- Legacy (flat, no prefix): `legacy/PUMP-101/modbus/temperature`

---

## Option 1: Single Instance, Multiple Sites

Edit `config/plant_topology.yaml` to add multiple sites under the same enterprise:

```yaml
version: "1.0"
enterprise: ABC
site: Plant-01  # Default site

areas:
  - name: Utilities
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

**To add Plant-02**, duplicate the entire `areas` section with a different site name:

```yaml
version: "1.0"
enterprise: ABC
site: "Plant-01"  # Primary site

# Plant-01 Configuration
plant_01:
  site: Plant-01
  areas:
    - name: Utilities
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

# Plant-02 Configuration
plant_02:
  site: Plant-02
  areas:
    - name: Packaging
      lines:
        - name: BottlingLine-1
          cells:
            - name: FillingCell
              assets:
                - id: FILLER-201
                  name: "Rotary Liquid Filler"
                  type: RotaryFiller
                  profile: high_speed_filler
                  publish_interval_ms: 500
                  metadata:
                    manufacturer: "Krones"
                    model: "Isobaric-200"
                    location: "Building B - Line 1"
```

**Note:** This approach requires modifying `src/engine/topology.py` to support multiple site roots. This is **not recommended** for production.

---

## Option 2: Multiple Instances (Recommended)

Run the **same script** in two terminals with different configs.

### Step 1: Create Plant-02 Config

Create `config/plant_topology_plant02.yaml`:

```yaml
version: "1.0"
enterprise: ABC
site: Plant-02

areas:
  - name: Packaging
    lines:
      - name: BottlingLine-1
        cells:
          - name: FillingCell
            assets:
              - id: FILLER-201
                name: "Rotary Liquid Filler"
                type: RotaryFiller
                profile: high_speed_filler
                publish_interval_ms: 500
                metadata:
                  manufacturer: "Krones"
                  model: "Isobaric-200"
                  location: "Building B - Line 1"
```

### Step 2: Run Both Plants

**Terminal 1 — Plant-01:**
```bash
python -m src.main
# Uses default: config/plant_topology.yaml
# Topics: ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature
```

**Terminal 2 — Plant-02:**
```bash
CONFIG_PATH=config/plant_topology_plant02.yaml API_PORT=8001 python -m src.main
# Uses: config/plant_topology_plant02.yaml
# Topics: ABC/Plant-02/Utilities/CoolingSystem/PumpStation-A/PUMP-201/edge/temperature
```

**That's it!** Same script, different configs, separate topics.

### Step 3: Docker Compose for Multiple Plants

**`docker/docker-compose.yml`:**
```yaml
services:
  mosquitto:
    image: eclipse-mosquitto:2
    ports:
      - "1883:1883"
      - "18083:18083"
    volumes:
      - ./mosquitto/config:/mosquitto/config

  uns-simulator-plant01:
    build: ..
    environment:
      - MQTT_HOST=mosquitto
      - MQTT_PORT=1883
      - TOPIC_PREFIX=ABC
      - API_PORT=8000
      - CONFIG_PATH=/app/config/plant_topology.yaml
    ports:
      - "8000:8000"
    depends_on:
      mosquitto:
        condition: service_healthy

  uns-simulator-plant02:
    build: ..
    environment:
      - MQTT_HOST=mosquitto
      - MQTT_PORT=1883
      - TOPIC_PREFIX=ABC
      - API_PORT=8001
      - CONFIG_PATH=/app/config/plant_topology_plant02.yaml
    ports:
      - "8001:8001"
    depends_on:
      mosquitto:
        condition: service_healthy
```

---

## Topic Structure

Topics include the full ISA-95 hierarchy (enterprise, site, area, line, cell) from the YAML config:

**Plant-01** (`config/plant_topology.yaml` with `enterprise: ABC`, `site: Plant-01`):
```
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/asset
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/state
ABC/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature
ABC/Plant-01/Packaging/BottlingLine-1/FillingCell/FILLER-01/edge/fill_pressure
```

**Plant-02** (`config/plant_topology_plant02.yaml` with `enterprise: ABC`, `site: Plant-02`):
```
ABC/Plant-02/Utilities/CoolingSystem/PumpStation-A/PUMP-201/asset
ABC/Plant-02/Utilities/CoolingSystem/PumpStation-A/PUMP-201/state
ABC/Plant-02/Utilities/CoolingSystem/PumpStation-A/PUMP-201/edge/temperature
ABC/Plant-02/Packaging/BottlingLine-1/FillingCell/FILLER-201/edge/fill_pressure
```

**Format:** `{prefix}/{enterprise}/{site}/{area}/{line}/{cell}/{asset_id}/{message_type}[/{sensor_name}]`

The `{prefix}` is set via `TOPIC_PREFIX` (e.g., `ABC`). If unset, the enterprise name from the YAML config is used as the prefix.

**Legacy topics** use a flat format that does NOT include the prefix or ISA-95 hierarchy:
```
legacy/{asset_id}/{protocol}/{sensor_name}
```
Example: `legacy/PUMP-101/modbus/temperature`

---

## Best Practices

1. **Use separate configs per plant** — one YAML file per plant
2. **Use different API ports** — 8000 for Plant-01, 8001 for Plant-02, etc.
3. **Share physics profiles** — `physics_profiles.yaml` can be shared across all plants
4. **Keep `.env` simple** — don't add `CONFIG_PATH` or `TOPIC_PREFIX` to `.env`

---

## Troubleshooting

**Issue:** Both plants show the same assets  
**Fix:** Make sure you're passing `CONFIG_PATH` on the command line for Plant-02

**Issue:** Topics are duplicated  
**Fix:** Don't set `TOPIC_PREFIX` in `.env` — leave it empty

**Issue:** Can't access both APIs  
**Fix:** Use different ports (8000, 8001, 8002, etc.)
