# Physics Engine

**File:** `src/engine/physics.py`

The Physics Engine computes 1-second differential steps for sensor values, including thermal dynamics, RPM ramping, and Gaussian sensor noise.

---

## Overview

```python
from src.engine.physics import load_physics_profiles, PhysicsInstance

# Load physics profiles from YAML
profiles = load_physics_profiles()  # Returns dict of profile_name -> config

# Create a physics instance for an asset
physics = PhysicsInstance(profile=profiles["centrifugal_pump_high_flow"])

# Simulate 1 second of operation
sensor_readings = physics.step(dt=1.0)
# Returns: {"temperature": {"value": 62.3, "unit": "°C"}, ...}
```

---

## Key Classes

### `PhysicsInstance`

Runtime physics simulation state for a single asset.

```python
class PhysicsInstance:
    def __init__(self, profile: Dict[str, Any], initial_temp: Optional[float] = None):
        self.profile = profile
        self.current_temp_c: float = initial_temp or profile["baseline"]["ambient_temp_c"]
        self.target_temp_c: float = profile["thermal"]["target_operating_temp_c"]
        self.current_rpm: float = 0.0
        self.target_rpm: float = profile["baseline"]["rpm"]
        self.sensors: Dict[str, SensorChannel] = {}
        self.fault_active: bool = False
        self.fault_type: Optional[str] = None
```

---

### `SensorChannel`

Represents a single simulated sensor with noise injection.

```python
class SensorChannel:
    def __init__(self, name: str, unit: str, noise_std_dev: float, baseline: Optional[float] = None):
        self.name = name
        self.unit = unit
        self.noise_std_dev = noise_std_dev
        self.baseline = baseline
        self._value: float = baseline if baseline is not None else 0.0

    def read_with_noise(self) -> float:
        """Return value with Gaussian noise applied."""
        return round(random.gauss(self._value, self.noise_std_dev), 4)
```

---

## Key Methods

### `step(dt=1.0) -> Dict[str, Any]`

Advance physics simulation by one time step.

```python
# Simulate 1 second
readings = physics.step(dt=1.0)

# Returns:
# {
#     "temperature": {"value": 62.3, "unit": "°C"},
#     "vibration": {"value": 2.1, "unit": "mm/s"},
#     "pressure": {"value": 6.2, "unit": "bar"}
# }
```

**What happens during `step()`:**
1. **RPM ramp:** Smoothly approach `target_rpm` (10% per second when running, 5% decay when stopped)
2. **Thermal dynamics:** Exponential heat buildup/cool-down
3. **Fault effects:** Apply fault-specific modifications (overheat, bearing wear, cavitation)
4. **Sensor update:** Compute raw values and apply Gaussian noise

---

### `set_running(running: bool)`

Update operational state (affects thermal dynamics).

```python
physics.set_running(True)   # Asset is running, heat builds up
physics.set_running(False)  # Asset is stopped, cools down
```

---

### `inject_fault(fault_type: str)`

Inject a fault condition into the simulation.

```python
physics.inject_fault("overheat")    # Rapid temperature increase
physics.inject_fault("bearing_wear") # Increasing vibration
physics.inject_fault("cavitation")   # Pressure instability
```

---

### `clear_fault()`

Clear any active fault condition.

```python
physics.clear_fault()
```

---

### `get_status() -> Dict[str, Any]`

Return current status snapshot for monitoring.

```python
status = physics.get_status()
# Returns:
# {
#     "current_temp_c": 62.3,
#     "current_rpm": 1750.0,
#     "target_rpm": 1750,
#     "fault_active": False,
#     "fault_type": None,
#     "is_running": True
# }
```

---

## Thermal Dynamics

### Heat Buildup (Running)

When the asset is running, temperature exponentially approaches `target_operating_temp_c`:

```python
temp_diff = target_temp_c - current_temp_c
current_temp_c += temp_diff * heat_buildup_rate * dt
```

**Example:**
- `target_temp_c = 62.0`
- `current_temp_c = 22.0` (ambient)
- `heat_buildup_rate = 0.05`
- `dt = 1.0`

```python
temp_diff = 62.0 - 22.0 = 40.0
current_temp_c += 40.0 * 0.05 * 1.0 = 2.0
# New temp: 24.0°C
```

### Cool Down (Stopped)

When the asset is stopped, temperature exponentially approaches `ambient_temp_c`:

```python
temp_diff = ambient_temp_c - current_temp_c
current_temp_c += temp_diff * cool_down_rate * dt
```

**Example:**
- `ambient_temp_c = 22.0`
- `current_temp_c = 62.0`
- `cool_down_rate = 0.02`
- `dt = 1.0`

```python
temp_diff = 22.0 - 62.0 = -40.0
current_temp_c += -40.0 * 0.02 * 1.0 = -0.8
# New temp: 61.2°C
```

---

## Sensor Noise

All sensor values have Gaussian noise applied:

```python
def read_with_noise(self) -> float:
    return round(random.gauss(self._value, self.noise_std_dev), 4)
```

**Example:**
- `value = 62.0`
- `noise_std_dev = 0.15`

```python
# Possible readings: 61.85, 62.12, 61.97, 62.23, ...
```

---

## Fault Effects

### Overheat

Rapid temperature increase:

```python
if fault_type == "overheat":
    current_temp_c += 2.0 * dt  # +2°C per second
```

### Bearing Wear

Increasing vibration baseline:

```python
if fault_type == "bearing_wear":
    _vibration_base += 0.15 * dt  # +0.15 mm/s per second
```

### Cavitation

Pressure instability and RPM reduction:

```python
if fault_type == "cavitation":
    current_rpm *= (1.0 - 0.02 * dt)  # -2% RPM per second
    pressure *= (0.5 + 0.5 * math.sin(tick_counter * 0.5))  # Oscillating pressure
```

---

## Physics Profiles

**File:** `config/physics_profiles.yaml`

### Available Profiles

| Profile | Description | Baseline RPM | Target Temp |
|---------|-------------|--------------|-------------|
| `centrifugal_pump_high_flow` | High-flow cooling water pump | 1750 | 62°C |
| `centrifugal_pump_low_flow` | Low-flow backup cooling tower pump | 1200 | 55°C |
| `rotary_screw_compressor` | Rotary screw air compressor | 2980 | 75°C |
| `refrigerated_air_dryer` | Refrigerated compressed air dryer | N/A | 35°C |
| `high_pressure_boiler` | High pressure steam boiler | N/A | 185°C |
| `high_speed_filler` | Rotary liquid filling machine | 1200 | 52°C |
| `linear_filler` | Linear liquid filling machine | N/A | 45°C |
| `high_speed_labeler` | High-speed labeling machine | 800 | 42°C |
| `rotary_capper` | Rotary capping machine | 600 | 48°C |
| `horizontal_cartoner` | Horizontal cartoning machine | N/A | 40°C |
| `six_axis_robot` | 6-axis industrial robotic arm | 120 | 50°C |
| `laser_welder` | Laser welding station | N/A | 55°C |
| `belt_conveyor` | Belt conveyor system | 1750 | 40°C |
| `machine_vision` | Machine vision inspection system | N/A | 35°C |
| `automated_stacker` | Automated stacker crane | N/A | 38°C |
| `pallet_wrapper` | Automatic pallet wrapping machine | N/A | 35°C |

---

## Creating Custom Profiles

Edit `config/physics_profiles.yaml`:

```yaml
profiles:
  my_custom_asset:
    description: "Custom asset simulation profile"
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

Then reference it in `plant_topology.yaml`:

```yaml
assets:
  - id: ASSET-001
    name: "Custom Asset"
    type: CustomType
    profile: my_custom_asset
    publish_interval_ms: 1000
```

---

## Performance

- **Step computation:** ~0.1ms per asset per tick
- **Memory:** ~2KB per asset instance
- **22 assets @ 1Hz:** ~2.2ms per tick (well within 1s budget)

---

## Troubleshooting

**Issue:** Temperature not changing  
**Fix:** Call `physics.set_running(True)` to enable heat buildup

**Issue:** Sensor values out of range  
**Fix:** Adjust `baseline` and `noise_std_dev` in physics profile

**Issue:** Fault not affecting simulation  
**Fix:** Call `physics.inject_fault(fault_type)` and verify `fault_active` is True

**Issue:** Profile not found  
**Fix:** Ensure profile name in `plant_topology.yaml` matches key in `physics_profiles.yaml` exactly