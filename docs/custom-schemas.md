# Custom JSON Schemas

This guide explains how to create and extend JSON Schemas for custom message types in the UNS Telemetry Simulator.

---

## Overview

JSON Schemas define the structure and validation rules for all published messages. The simulator uses [Draft 2020-12](https://json-schema.org/draft/2020-12/schema) schemas.

**Directory:** `schemas/`

**Current schemas:**
- `asset.json` — Asset birth certificate
- `state.json` — State transition event
- `edge.json` — Edge telemetry
- `alert.json` — Alert notification

---

## Schema Structure

### Basic Template

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/my_schema.json",
  "title": "MySchemaTitle",
  "description": "Description of what this schema validates",
  "type": "object",
  "required": ["field1", "field2"],
  "properties": {
    "field1": {
      "type": "string",
      "description": "Field description"
    },
    "field2": {
      "type": "number",
      "minimum": 0,
      "maximum": 100
    }
  },
  "additionalProperties": false
}
```

---

## Field Reference

### `$schema` (required)

JSON Schema version identifier.

```json
"$schema": "https://json-schema.org/draft/2020-12/schema"
```

---

### `$id` (required)

Unique identifier for the schema (usually a URL).

```json
"$id": "https://raw.githubusercontent.com/your-org/unified-namespace-schemas/main/schemas/my_schema.json"
```

---

### `title` (required)

Human-readable schema name.

```json
"title": "UNSCustomMessagePayload"
```

---

### `description` (required)

Detailed description of the schema's purpose.

```json
"description": "Schema for custom production count messages"
```

---

### `type` (required)

Root type (usually `"object"` for messages).

```json
"type": "object"
```

---

### `required` (required)

List of required field names.

```json
"required": ["timestamp", "asset_id", "value"]
```

---

### `properties` (required)

Object defining each field's type and constraints.

```json
"properties": {
  "timestamp": {
    "type": "string",
    "format": "date-time"
  },
  "value": {
    "type": "number"
  }
}
```

---

### `additionalProperties` (optional)

Control whether extra fields are allowed.

```json
"additionalProperties": false  // Strict validation
```

```json
"additionalProperties": true   // Allow extra fields
```

---

## Data Types

### String

```json
{
  "type": "string",
  "minLength": 1,
  "maxLength": 100,
  "pattern": "^[A-Z]{2}-[0-9]{3}$"
}
```

**Formats:**
- `"date-time"` — ISO-8601 timestamp
- `"email"` — Email address
- `"uri"` — URI/URL
- `"uuid"` — UUID

---

### Number

```json
{
  "type": "number",
  "minimum": 0,
  "maximum": 100,
  "multipleOf": 0.1
}
```

**Types:**
- `"number"` — Float or integer
- `"integer"` — Integer only

---

### Integer

```json
{
  "type": "integer",
  "minimum": 0,
  "maximum": 1000
}
```

---

### Boolean

```json
{
  "type": "boolean"
}
```

---

### Array

```json
{
  "type": "array",
  "items": {
    "type": "string"
  },
  "minItems": 1,
  "maxItems": 10
}
```

---

### Object

```json
{
  "type": "object",
  "required": ["nested_field"],
  "properties": {
    "nested_field": {
      "type": "string"
    }
  }
}
```

---

### Enum

```json
{
  "type": "string",
  "enum": ["GOOD", "UNCERTAIN", "BAD"]
}
```

---

## Creating a Custom Schema

### Example: Production Count Message

**Use case:** Track production counts for packaging line assets.

**Step 1: Create schema file**

`schemas/count.json`:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://raw.githubusercontent.com/your-org/unified-namespace-schemas/main/schemas/count.json",
  "title": "UNSProductionCountPayload",
  "description": "Production count message for packaging line assets",
  "type": "object",
  "required": [
    "timestamp",
    "asset_id",
    "count",
    "unit",
    "shift_id"
  ],
  "properties": {
    "timestamp": {
      "type": "string",
      "format": "date-time",
      "description": "ISO-8601 UTC timestamp"
    },
    "asset_id": {
      "type": "string",
      "description": "Asset identifier"
    },
    "count": {
      "type": "integer",
      "minimum": 0,
      "description": "Total production count"
    },
    "unit": {
      "type": "string",
      "enum": ["units", "cases", "pallets"],
      "description": "Count unit type"
    },
    "shift_id": {
      "type": "string",
      "pattern": "^[A-Z]-[0-9]{3}$",
      "description": "Shift identifier (e.g., A-001)"
    },
    "reject_count": {
      "type": "integer",
      "minimum": 0,
      "description": "Number of rejected units"
    },
    "metadata": {
      "type": "object",
      "properties": {
        "operator_id": { "type": "string" },
        "batch_id": { "type": "string" }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": false
}
```

**Step 2: Register in validator**

Edit `src/formatters/validator.py`:

```python
AVAILABLE_SCHEMAS = {
    "asset": "asset.json",
    "state": "state.json",
    "edge": "edge.json",
    "alert": "alert.json",
    "count": "count.json"  # Add this line
}
```

**Step 3: Use in code**

```python
# In simulator engine
payload = {
    "timestamp": now,
    "asset_id": "FILLER-01",
    "count": 1234,
    "unit": "units",
    "shift_id": "A-001",
    "reject_count": 5
}

errors = validator.validate_payload("count", payload)
if not errors:
    topic = topology.resolve_topic("FILLER-01", "count")
    await mqtt.publish(topic, payload)
```

---

## Example: KPI Message

**Use case:** Track key performance indicators (OEE, availability, performance).

`schemas/kpi.json`:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://raw.githubusercontent.com/your-org/unified-namespace-schemas/main/schemas/kpi.json",
  "title": "UNSKPIPayload",
  "description": "Key performance indicator message",
  "type": "object",
  "required": [
    "timestamp",
    "asset_id",
    "kpi_name",
    "value",
    "unit"
  ],
  "properties": {
    "timestamp": {
      "type": "string",
      "format": "date-time"
    },
    "asset_id": {
      "type": "string"
    },
    "kpi_name": {
      "type": "string",
      "enum": [
        "oee",
        "availability",
        "performance",
        "quality",
        "throughput"
      ]
    },
    "value": {
      "type": "number",
      "minimum": 0,
      "maximum": 100
    },
    "unit": {
      "type": "string",
      "enum": ["%", "units/hour", "ratio"]
    },
    "calculation_period_s": {
      "type": "integer",
      "minimum": 1,
      "description": "Period over which KPI was calculated"
    }
  },
  "additionalProperties": false
}
```

---

## Example: Edge Message with Metadata

Extending the existing `edge` schema with custom metadata fields.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://raw.githubusercontent.com/your-org/unified-namespace-schemas/main/schemas/edge.json",
  "title": "UNSEdgeTelemetryPayload",
  "type": "object",
  "required": [
    "timestamp",
    "name",
    "value",
    "unit",
    "quality"
  ],
  "properties": {
    "timestamp": {
      "type": "string",
      "format": "date-time"
    },
    "name": {
      "type": "string"
    },
    "value": {
      "type": "number"
    },
    "unit": {
      "type": "string"
    },
    "quality": {
      "type": "string",
      "enum": ["GOOD", "UNCERTAIN", "BAD"],
      "default": "GOOD"
    },
    "metadata": {
      "type": "object",
      "properties": {
        "asset_id": { "type": "string" },
        "sensor_id": { "type": "string" },
        "fault_active": { "type": "boolean" },
        "custom_field_1": { "type": "string" },
        "custom_field_2": { "type": "number" }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": false
}
```

---

## Validation Rules

### Required Fields

Always mark critical fields as required:

```json
"required": ["timestamp", "asset_id", "value"]
```

---

### Type Constraints

Use specific types and ranges:

```json
{
  "type": "number",
  "minimum": 0,
  "maximum": 100
}
```

---

### String Patterns

Use regex patterns for formatted strings:

```json
{
  "type": "string",
  "pattern": "^[A-Z]{2}-[0-9]{3}$"
}
```

**Common patterns:**
- Asset IDs: `^[A-Z]+-[0-9]{3}$` (e.g., `PUMP-101`)
- Shift IDs: `^[A-Z]-[0-9]{3}$` (e.g., `A-001`)
- Timestamps: Use `"format": "date-time"` instead of pattern

---

### Enumerations

Use enums for fixed value sets:

```json
{
  "type": "string",
  "enum": ["GOOD", "UNCERTAIN", "BAD"]
}
```

---

### Nested Objects

Define complex nested structures:

```json
{
  "type": "object",
  "required": ["nested_field"],
  "properties": {
    "nested_field": {
      "type": "object",
      "properties": {
        "sub_field": { "type": "string" }
      }
    }
  }
}
```

---

## Testing Schemas

### Validate Schema Syntax

```bash
python3 -c "
import json
from jsonschema import Draft202012Validator

with open('schemas/my_schema.json') as f:
    schema = json.load(f)

Draft202012Validator.check_schema(schema)
print('Schema is valid')
"
```

---

### Test Payload Validation

```python
from src.formatters.validator import SchemaValidator

validator = SchemaValidator()

# Valid payload
valid_payload = {
    "timestamp": "2026-07-24T14:30:00Z",
    "asset_id": "PUMP-101",
    "value": 62.3
}

errors = validator.validate_payload("my_schema", valid_payload)
print(f"Errors: {errors}")  # Should be empty

# Invalid payload
invalid_payload = {
    "timestamp": "2026-07-24T14:30:00Z",
    "asset_id": "PUMP-101"
    # Missing required field: "value"
}

errors = validator.validate_payload("my_schema", invalid_payload)
print(f"Errors: {errors}")  # Should show missing field error
```

---

### Unit Test

```python
import pytest
from src.formatters.validator import SchemaValidator

@pytest.fixture
def validator():
    return SchemaValidator()

def test_valid_payload(validator):
    payload = {
        "timestamp": "2026-07-24T14:30:00Z",
        "asset_id": "PUMP-101",
        "value": 62.3
    }
    errors = validator.validate_payload("my_schema", payload)
    assert len(errors) == 0

def test_invalid_payload(validator):
    payload = {
        "timestamp": "2026-07-24T14:30:00Z",
        "asset_id": "PUMP-101"
        # Missing "value"
    }
    errors = validator.validate_payload("my_schema", payload)
    assert len(errors) > 0
    assert "'value' is a required property" in errors[0]
```

---

## Best Practices

1. **Use Draft 2020-12** — Always specify `"$schema": "https://json-schema.org/draft/2020-12/schema"`
2. **Set `additionalProperties: false`** — Enforce strict validation
3. **Document all fields** — Add `"description"` to every property
4. **Use appropriate types** — `integer` for counts, `number` for measurements
5. **Set reasonable constraints** — Use `minimum`, `maximum`, `minLength`, `maxLength`
6. **Use enums for fixed values** — State, quality, status fields
7. **Version schemas** — Include version in `$id` URL
8. **Test thoroughly** — Validate both valid and invalid payloads

---

## Schema Registry

### Current Schemas

| Schema | File | Purpose | Required Fields |
|--------|------|---------|-----------------|
| `asset` | `asset.json` | Asset birth certificate | timestamp, asset_id, name, asset_type, manufacturer, model, location, profile, publish_interval_ms |
| `state` | `state.json` | State transition | timestamp, asset_id, current_state, previous_state, transition_trigger |
| `edge` | `edge.json` | Edge telemetry | timestamp, name, value, unit, quality |
| `alert` | `alert.json` | Alert notification | timestamp, asset_id, severity, alarm_code, message |

---

## Troubleshooting

**Issue:** Schema validation fails unexpectedly  
**Fix:** Check error messages for field path (e.g., `$.metadata.asset_id`), compare against schema definition

**Issue:** Schema not loading  
**Fix:** Add schema filename to `AVAILABLE_SCHEMAS` in `validator.py`, verify JSON syntax

**Issue:** `additionalProperties: false` blocking valid fields  
**Fix:** Add missing fields to `properties` or set `additionalProperties: true`

**Issue:** Timestamp validation failing  
**Fix:** Ensure timestamps are ISO-8601 format with timezone (e.g., `2026-07-24T14:30:00Z`)

**Issue:** Enum validation failing  
**Fix:** Check exact string match (case-sensitive), verify value is in enum list