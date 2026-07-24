# Schema Validator

**File:** `src/formatters/validator.py`

The Schema Validator pre-loads JSON Schemas and validates all published payloads against Draft 2020-12 standards.

---

## Overview

```python
from src.formatters.validator import SchemaValidator

# Initialize validator (loads all schemas from schemas/ directory)
validator = SchemaValidator()

# Validate a payload
errors = validator.validate_payload("edge", payload)
if errors:
    print("Validation failed:", errors)
else:
    print("Payload is valid")
```

---

## Key Classes

### `SchemaValidator`

Thread-safe schema validator that pre-compiles all schemas at startup.

```python
class SchemaValidator:
    def __init__(self, schemas_dir: Optional[str] = None):
        self._validators: Dict[str, Draft202012Validator] = {}
        self._load_all_schemas()
```

---

## Key Methods

### `validate_payload(schema_name, payload) -> list`

Validate a payload against a named schema.

```python
errors = validator.validate_payload("edge", {
    "timestamp": "2026-07-24T14:30:00Z",
    "name": "temperature",
    "value": 62.3,
    "unit": "°C",
    "quality": "GOOD"
})

if errors:
    # Returns list of error strings:
    # ["$.metadata: 'metadata' is a required property"]
    print("Validation failed:", errors)
else:
    print("Payload is valid")
```

**Parameters:**
- `schema_name`: One of `"asset"`, `"state"`, `"edge"`, `"alert"`
- `payload`: Dictionary to validate

**Returns:** List of error message strings (empty list = valid)

---

### `is_valid(schema_name, payload) -> bool`

Quick validity check.

```python
if validator.is_valid("edge", payload):
    await mqtt.publish(topic, payload)
else:
    logger.warning("Invalid payload, skipping publish")
```

---

### `get_loaded_schemas() -> list`

Return list of successfully loaded schema names.

```python
schemas = validator.get_loaded_schemas()
print(f"Loaded schemas: {schemas}")  # ['asset', 'state', 'edge', 'alert']
```

---

## Available Schemas

### `asset` — Asset Birth Certificate

Static metadata published once on startup (retained message).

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

**Required fields:** `timestamp`, `asset_id`, `name`, `asset_type`, `manufacturer`, `model`, `location`, `profile`, `publish_interval_ms`

---

### `state` — State Transition Event

Published when an asset changes state.

```json
{
  "timestamp": "2026-07-24T14:30:00Z",
  "asset_id": "PUMP-101",
  "current_state": "RUNNING",
  "previous_state": "STARTING",
  "transition_trigger": "auto_start"
}
```

**Required fields:** `timestamp`, `asset_id`, `current_state`, `previous_state`, `transition_trigger`

**Valid `current_state` values:** `STOPPED`, `STARTING`, `RUNNING`, `FAULT`, `MAINTENANCE`

---

### `edge` — Edge Telemetry

Per-sensor telemetry reading published every tick.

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

**Required fields:** `timestamp`, `name`, `value`, `unit`, `quality`

**Valid `quality` values:** `GOOD`, `UNCERTAIN`, `BAD`

---

### `alert` — Alert Notification

Published when thresholds are violated or faults occur.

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

**Required fields:** `timestamp`, `asset_id`, `severity`, `alarm_code`, `message`

**Severity levels:** 1 (low) to 5 (critical)

---

## Error Handling

Validation errors are caught gracefully and logged without interrupting the simulation loop:

```python
# In simulator engine
errors = self.validator.validate_payload("edge", payload)
if errors:
    logger.warning("Edge payload validation failed: %s", errors)
    continue  # Skip this payload, continue simulation
await mqtt.publish(topic, payload)
```

---

## Schema Compilation

Schemas are compiled into `Draft202012Validator` instances at startup for performance:

```python
def _create_validator(schema: Dict[str, Any]) -> Draft202012Validator:
    return Draft202012Validator(schema)
```

**Compilation time:** ~5ms per schema  
**Validation time:** ~0.1ms per payload

---

## Extending Schemas

### Adding a New Schema

1. Create `schemas/my_schema.json`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/my_schema.json",
  "title": "MyCustomSchema",
  "type": "object",
  "required": ["timestamp", "value"],
  "properties": {
    "timestamp": {
      "type": "string",
      "format": "date-time"
    },
    "value": {
      "type": "number"
    }
  }
}
```

2. Register in `validator.py`:

```python
AVAILABLE_SCHEMAS = {
    "asset": "asset.json",
    "state": "state.json",
    "edge": "edge.json",
    "alert": "alert.json",
    "my_schema": "my_schema.json"  # Add this line
}
```

3. Use in code:

```python
errors = validator.validate_payload("my_schema", payload)
```

---

## Performance

- **Schema compilation:** ~20ms total (4 schemas)
- **Validation:** ~0.1ms per payload
- **Memory:** ~10KB per validator instance

---

## Troubleshooting

**Issue:** Schema not found  
**Fix:** Add schema filename to `AVAILABLE_SCHEMAS` dict in `validator.py`

**Issue:** Validation fails unexpectedly  
**Fix:** Check error messages for path (e.g., `$.metadata.asset_id`) and compare against schema definition

**Issue:** Schemas not loading  
**Fix:** Verify `schemas/` directory exists and contains valid JSON files

**Issue:** Performance degradation  
**Fix:** Schemas are compiled once at startup; validation is fast. Check for excessive logging in tight loops