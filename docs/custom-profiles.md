# Custom Physics Profiles

This guide explains how to create custom physics profiles for new asset types in the UNS Telemetry Simulator.

---

## Overview

Physics profiles define how simulated assets behave, including:
- Thermal dynamics (heat buildup, cool-down)
- Sensor characteristics (noise, baselines)
- Operating limits (temperature, vibration, RPM)
- Fault behaviors

**File:** `config/physics_profiles.yaml`

---

## Profile Structure

```yaml
profiles:
  my_custom_asset:
    description: "Human-readable description"
    baseline:
      rpm: 1500
      ambient_temp_c: 25.0
    operating_limits:
      max_rpm: 2000
      max_temp_c: 80.0
      warning_temp_c: 70.0
      max_vibration_mms: 5.0
      warning_vibration_mms: 2.5
    thermal:
      heat_buildup_rate: 0.06
      cool_down_rate: 0.03
      target_operating_temp_c: 55.0
    sensors:
      - name: temperature
        unit: "°C"
        noise_std_dev: 0.2
      - name: custom_sensor
        unit: "units"
        baseline: 100.0
        noise_std_dev: 1.5
```

---

## Field Reference

### `description` (required)

Human-readable description of the profile.

```yaml
description: "High-speed conveyor belt system"
```

---

### `baseline` (optional)

Nominal operating values when the asset is running.

| Field | Type | Unit | Description |
|-------|------|------|-------------|
| `rpm` | float | RPM | Target rotational speed |
| `ambient_temp_c` | float | °C | Ambient temperature (cool-down target) |
| `flow_rate_m3h` | float | m³/h | Flow rate (for pumps, compressors) |
| `units_per_min` | float | units/min | Production rate (for fillers, packagers) |

**Example:**
```yaml
baseline:
  rpm: 1750
  ambient_temp_c: 22.0
  flow_rate_m3h: 45.0
```

---

### `operating_limits` (required)

Safety thresholds for asset operation.

| Field | Type | Unit | Description |
|-------|------|------|-------------|
| `max_rpm` | float | RPM | Maximum safe RPM |
| `max_temp_c` | float | °C | Critical temperature limit (triggers alert) |
| `warning_temp_c` | float | °C | Warning temperature (logs warning) |
| `max_vibration_mms` | float | mm/s | Maximum safe vibration |
| `warning_vibration_mms` | float | mm/s | Warning vibration threshold |

**Example:**
```yaml
operating_limits:
  max_rpm: 2200
  max_temp_c: 85.0
  warning_temp_c: 75.0
  max_vibration_mms: 10.0
  warning_vibration_mms: 4.5
```

---

### `thermal` (required)

Thermal dynamics parameters.

| Field | Type | Unit | Description |
|-------|------|------|-------------|
| `heat_buildup_rate` | float | 1/s | Rate of temperature increase when running (0-1) |
| `cool_down_rate` | float | 1/s | Rate of temperature decrease when stopped (0-1) |
| `target_operating_temp_c` | float | °C | Target temperature when running |

**Formula:**
```python
# Heat buildup (running)
temp_diff = target_temp_c - current_temp_c
current_temp_c += temp_diff * heat_buildup_rate * dt

# Cool down (stopped)
temp_diff = ambient_temp_c - current_temp_c
current_temp_c += temp_diff * cool_down_rate * dt
```

**Example:**
```yaml
thermal:
  heat_buildup_rate: 0.05
  cool_down_rate: 0.02
  target_operating_temp_c: 62.0
```

**Guidelines:**
- `heat_buildup_rate`: 0.03-0.10 (higher = faster warm-up)
- `cool_down_rate`: 0.01-0.05 (higher = faster cool-down)
- `target_operating_temp_c`: 40-200°C (depending on asset type)

---

### `sensors` (required)

List of simulated sensor channels.

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | Sensor name (used in MQTT topic) |
| `unit` | string | Engineering unit (e.g., "°C", "mm/s", "bar") |
| `noise_std_dev` | float | Standard deviation for Gaussian noise |
| `baseline` | float (optional) | Fixed baseline value (if not computed from physics) |

**Example:**
```yaml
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

**Guidelines:**
- `noise_std_dev`: 0.01-1.0 (higher = more noise)
- Use `baseline` for sensors with fixed values (pressure, level)
- Omit `baseline` for sensors computed from physics (temperature, vibration)

---

## Creating a Custom Profile

### Step 1: Define the Profile

Edit `config/physics_profiles.yaml`:

```yaml
profiles:
  conveyor_belt_heavy:
    description: "Heavy-duty conveyor belt system"
    baseline:
      rpm: 1750
      ambient_temp_c: 25.0
    operating_limits:
      max_rpm: 2000
      max_temp_c: 70.0
      warning_temp_c: 60.0
      max_vibration_mms: 6.0
      warning_vibration_mms: 3.0
    thermal:
      heat_buildup_rate: 0.04
      cool_down_rate: 0.02
      target_operating_temp_c: 45.0
    sensors:
      - name: temperature
        unit: "°C"
        noise_std_dev: 0.2
      - name: belt_speed
        unit: "m/s"
        baseline: 2.5
        noise_std_dev: 0.05
      - name: motor_current
        unit: "A"
        baseline: 15.0
        noise_std_dev: 0.5
      - name: vibration
        unit: "mm/s"
        noise_std_dev: 0.1
```

### Step 2: Reference in Topology

Edit `config/plant_topology.yaml`:

```yaml
assets:
  - id: CONV-003
    name: "Heavy-Duty Conveyor Belt"
    type: BeltConveyor
    profile: conveyor_belt_heavy
    publish_interval_ms: 1000
    metadata:
      manufacturer: "Dorner"
      model: "2200 Series"
      location: "Building C - Line 2"
```

### Step 3: Test the Profile

```bash
# Validate YAML syntax
python3 -c "import yaml; yaml.safe_load(open('config/physics_profiles.yaml'))"

# Start simulator
python -m src.main

# Verify sensor values
curl http://localhost:8000/api/v1/assets/CONV-003
```

---

## Profile Examples

### Centrifugal Pump

```yaml
centrifugal_pump_high_flow:
  description: "High-flow cooling water pump"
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

### Rotary Screw Compressor

```yaml
rotary_screw_compressor:
  description: "Rotary screw air compressor"
  baseline:
    rpm: 2980
    ambient_temp_c: 25.0
  operating_limits:
    max_rpm: 3500
    max_temp_c: 90.0
    warning_temp_c: 80.0
    max_vibration_mms: 8.0
    warning_vibration_mms: 3.5
  thermal:
    heat_buildup_rate: 0.07
    cool_down_rate: 0.03
    target_operating_temp_c: 75.0
  sensors:
    - name: temperature
      unit: "°C"
      noise_std_dev: 0.2
    - name: vibration
      unit: "mm/s"
      noise_std_dev: 0.08
    - name: discharge_pressure
      unit: "bar"
      baseline: 7.5
      noise_std_dev: 0.1
    - name: air_flow
      unit: "m³/min"
      baseline: 12.0
      noise_std_dev: 0.3
```

### Industrial Robot

```yaml
six_axis_robot:
  description: "6-axis industrial robotic arm"
  baseline:
    rpm: 120
    ambient_temp_c: 22.0
  operating_limits:
    max_rpm: 180
    max_temp_c: 60.0
    warning_temp_c: 50.0
    max_vibration_mms: 4.0
    warning_vibration_mms: 1.8
  thermal:
    heat_buildup_rate: 0.03
    cool_down_rate: 0.04
    target_operating_temp_c: 50.0
  sensors:
    - name: temperature
      unit: "°C"
      noise_std_dev: 0.1
    - name: joint_1_position
      unit: "deg"
      baseline: 0.0
      noise_std_dev: 0.05
    - name: joint_2_position
      unit: "deg"
      baseline: 0.0
      noise_std_dev: 0.05
    - name: current_draw
      unit: "A"
      baseline: 8.5
      noise_std_dev: 0.3
    - name: vibration
      unit: "mm/s"
      noise_std_dev: 0.06
```

---

## Testing Profiles

### Unit Test

```python
import asyncio
from src.engine.physics import PhysicsInstance

async def test_profile():
    profile = {
        "baseline": {"rpm": 1750, "ambient_temp_c": 22.0},
        "operating_limits": {
            "max_temp_c": 85.0,
            "warning_temp_c": 75.0,
            "max_vibration_mms": 10.0,
            "warning_vibration_mms": 4.5
        },
        "thermal": {
            "heat_buildup_rate": 0.05,
            "cool_down_rate": 0.02,
            "target_operating_temp_c": 62.0
        },
        "sensors": [
            {"name": "temperature", "unit": "°C", "noise_std_dev": 0.15},
            {"name": "vibration", "unit": "mm/s", "noise_std_dev": 0.05}
        ]
    }
    
    physics = PhysicsInstance(profile=profile)
    
    # Simulate 10 seconds
    for i in range(10):
        physics.set_running(True)
        readings = physics.step(dt=1.0)
        print(f"Tick {i+1}: temp={readings['temperature']['value']:.2f}°C")
    
    # Check temperature is approaching target
    assert physics.current_temp_c > 50.0
    assert physics.current_temp_c < 70.0

asyncio.run(test_profile())
```

### Integration Test

```bash
# Start simulator with custom profile
python -m src.main

# Subscribe to MQTT topics
mosquitto_sub -h localhost -t "ABC/Plant-01/+/+/+/CONV-003/edge/#" -v

# Verify sensor values are within expected range
```

---

## Best Practices

1. **Start with existing profiles** — Copy and modify similar asset profiles
2. **Use realistic values** — Research actual operating parameters for asset types
3. **Test thoroughly** — Verify thermal dynamics and sensor noise behave realistically
4. **Document assumptions** — Add comments in YAML for non-obvious values
5. **Version control** — Commit profile changes with descriptive messages
6. **Validate limits** — Ensure `max_temp_c > warning_temp_c > target_operating_temp_c`
7. **Calibrate noise** — Start with low `noise_std_dev` and increase as needed

---

## Troubleshooting

**Issue:** Temperature not changing  
**Fix:** Ensure `heat_buildup_rate` > 0 and call `physics.set_running(True)`

**Issue:** Temperature overshooting target  
**Fix:** Reduce `heat_buildup_rate` or increase `cool_down_rate`

**Issue:** Sensor values out of range  
**Fix:** Adjust `baseline` and `noise_std_dev` values

**Issue:** Profile not found  
**Fix:** Ensure profile name in `plant_topology.yaml` matches key in `physics_profiles.yaml` exactly (case-sensitive)

**Issue:** Vibration too high  
**Fix:** Reduce `noise_std_dev` for vibration sensor, check `max_vibration_mms` limit