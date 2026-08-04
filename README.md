# Unified Namespace Schemas

An open-source, configurable telemetry simulator and JSON Schema specification engine for Unified Namespace (UNS) architectures. It models industrial enterprise hierarchies (ISA-95), operational state machines, real-time physical telemetry, and fault conditions, publishing validated messages to an MQTT broker.

[![UNS Simulator CI](https://github.com/nimish-nirmal/unified-namespace-schemas/actions/workflows/ci.yml/badge.svg)](https://github.com/nimish-nirmal/unified-namespace-schemas/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![MQTT](https://img.shields.io/badge/MQTT-3.1.1-orange.svg)](https://mqtt.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-blue.svg)](https://www.docker.com/)
[![JSON Schema](https://img.shields.io/badge/JSON_Schema-Draft_2020--12-red.svg)](https://json-schema.org/)
[![ISA-95](https://img.shields.io/badge/ISA--95-Compliant-purple.svg)](https://www.isa.org/)
<<<<<<< HEAD
=======
[![CI/CD](https://img.shields.io/badge/CI%2FCD-GitHub_Actions-brightgreen.svg)](https://github.com/features/actions)
>>>>>>> 347060d (docs: add tech stack, compliance, and CI/CD badges to README)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)


---

## Overview

Unlike static payload generators, this project simulates industrial operations in real time. It utilizes configurable topology structures based on ISA-95 standards, physics calculation models, state machine transitions, and a control interface for manual state changes and fault injection.

### Key Capabilities

- **ISA-95 Topic Tree:** Automatically generates MQTT topic hierarchies using the standard `{enterprise}/{site}/{area}/{line}/{cell}/{asset}/{messageType}` pattern.
- **YAML Topology Configuration:** Define enterprise structures, equipment cells, and asset profiles in a single configuration file.
- **Physics Simulation Engine:** Computes 1-second differential steps for sensor values including thermal dynamics (exponential heat/cool), RPM ramping, and Gaussian sensor noise.
- **State Machine & Lifecycle Management:** Models asset operational states (`STOPPED`, `STARTING`, `RUNNING`, `FAULT`, `MAINTENANCE`) with enforced valid transitions and automatic start sequencing.
- **JSON Schema Validation:** Pre-loads Draft 2020-12 schemas and validates every published payload against `asset`, `state`, `edge`, and `alert` schemas.
- **Control & Fault Injection API:** HTTP API to trigger operational state transitions and inject condition faults (`bearing_wear`, `overheat`, `cavitation`).
- **Turnkey Deployment:** Ready-to-use Docker Compose environment with EMQX MQTT broker.

---

## Quick Start

### Prerequisites

- Python 3.11+
- Docker & Docker Compose (for containerized deployment)
- MQTT broker (EMQX provided via Docker Compose)

### Local Development

```bash
# Clone the repository
git clone https://github.com/nimish-nirmal/unified-namespace-schemas.git
cd unified-namespace-schemas

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the simulator (connects to MQTT at localhost:1883)
python -m src.main
```

### Docker Deployment

```bash
# Start EMQX broker and simulator
cd docker
docker compose up -d

# Check logs
docker compose logs -f uns-simulator

# Access EMQX dashboard: http://localhost:18083 (admin/admin)
# Access REST API: http://localhost:8000/docs
```

---

## Project Structure

```
unified-namespace-schemas/
├── config/
│   ├── plant_topology.yaml       # ISA-95 enterprise hierarchy
│   └── physics_profiles.yaml     # Physics simulation profiles
├── schemas/
│   ├── asset.json                # Asset birth certificate schema
│   ├── state.json                # Operational state schema
│   ├── edge.json                 # Edge telemetry schema
│   └── alert.json                # Alert notification schema
├── src/
│   ├── main.py                   # Application entry point
│   ├── engine/
│   │   ├── topology.py           # Topology tree builder
│   │   ├── physics.py            # Physics simulation engine
│   │   └── state_machine.py      # Operational state machine
│   ├── formatters/
│   │   └── validator.py          # JSON Schema validator
│   ├── publishers/
│   │   └── mqtt_client.py        # Async MQTT publisher
│   └── api/
│       └── server.py             # FastAPI REST API
├── docker/
│   ├── docker-compose.yml        # Multi-service deployment
│   └── Dockerfile                # Simulator container image
├── Product_Requirement_Document.md
├── Architecture.md
├── FlowDiagram.md
├── Development_Phases.md
├── requirements.txt
└── .gitignore
```

---

## Configuration

### Plant Topology (`config/plant_topology.yaml`)

Defines the ISA-95 enterprise hierarchy. The default configuration includes:

- **Enterprise:** ABC
- **Site:** Plant-01
- **Areas:** Utilities (CoolingSystem), Packaging (BottlingLine-1)
- **Assets:** 22 assets

Each asset specifies:
- `id`: Unique identifier
- `name`: Human-readable name
- `type`: Asset classification (e.g., CentrifugalPump, RotaryFiller)
- `profile`: Reference to a physics simulation profile
- `publish_interval_ms`: Telemetry publishing frequency
- `metadata`: Manufacturer, model, location

### Physics Profiles (`config/physics_profiles.yaml`)

Defines simulation behavior for each asset type:

- **Baseline:** RPM, flow rate, ambient temperature
- **Operating Limits:** Max RPM, temperature thresholds, vibration limits
- **Thermal Dynamics:** Heat buildup rate, cool-down rate, target temperature
- **Sensors:** Named channels with units, noise standard deviation, and optional baselines

---

## MQTT Topic Hierarchy

Messages are published to topics following the ISA-95 hierarchy. The first segment (the **topic prefix**) is configurable via the `TOPIC_PREFIX` environment variable — set it to your company or namespace name (e.g. `UnifiedNamespace`, `AcmeCorp`). If not set, it falls back to the `enterprise` field in `plant_topology.yaml`.

```
{TOPIC_PREFIX}/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/asset
{TOPIC_PREFIX}/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/state
{TOPIC_PREFIX}/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/temperature
{TOPIC_PREFIX}/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/vibration
{TOPIC_PREFIX}/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/edge/pressure
{TOPIC_PREFIX}/Plant-01/Utilities/CoolingSystem/PumpStation-A/PUMP-101/alert
```

### Message Types

| Type | Schema | Description | Retained |
|------|--------|-------------|----------|
| `asset` | asset.json | Birth certificate with asset metadata | Yes |
| `state` | state.json | Operational state transition event | No |
| `edge` | edge.json | Per-sensor telemetry reading | No |
| `alert` | alert.json | Alert and fault notification | No |
| `legacy` | legacy.json | Legacy protocol data (Modbus TCP registers, OPC-UA node IDs) | No |

---

## REST API

The simulator exposes a FastAPI-based REST API on port 8000.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check with asset counts |
| `GET` | `/api/v1/assets` | List all assets with state and physics status |
| `POST` | `/api/v1/assets/{id}/state` | Force a state transition |
| `POST` | `/api/v1/assets/{id}/inject-fault` | Inject a fault condition |

### Example: Force State Transition

```bash
curl -X POST http://localhost:8000/api/v1/assets/PUMP-101/state \
  -H "Content-Type: application/json" \
  -d '{"target_state": "STARTING", "trigger": "manual"}'
```

### Example: Inject Fault

```bash
curl -X POST http://localhost:8000/api/v1/assets/FILLER-01/inject-fault \
  -H "Content-Type: application/json" \
  -d '{"fault_type": "overheat", "fault_code": "OVERHEAT_001"}'
```

Interactive API documentation is available at `http://localhost:8000/docs`.

---

## Environment Variables

Copy `.env.example` to `.env` and customize as needed. The simulator reads environment variables from `.env` if present.

| Variable | Default | Description |
|----------|---------|-------------|
| `TOPIC_PREFIX` | (enterprise from YAML) | First segment of all MQTT topics (e.g., "UnifiedNamespace") |
| `MQTT_HOST` | localhost | MQTT broker hostname |
| `MQTT_PORT` | 1883 | MQTT broker port |
| `MQTT_USER` | "" | MQTT username |
| `MQTT_PASSWORD` | "" | MQTT password |
| `MQTT_QOS` | 1 | Quality of Service (0 or 1) |
| `MQTT_CLIENT_ID` | uns-simulator | MQTT client identifier |
| `API_HOST` | 0.0.0.0 | REST API bind address |
| `API_PORT` | 8000 | REST API port |
| `LOG_LEVEL` | INFO | Logging level (DEBUG, INFO, WARNING, ERROR) |

---

## Architecture

The system is composed of six primary subsystems:

1. **Topology Engine** — Loads YAML topology and constructs an ISA-95 node tree with topic resolution
2. **Physics Engine** — Computes 1-second differential steps for thermal dynamics, RPM, and sensor values with Gaussian noise
3. **State Machine** — Manages per-asset operational lifecycle with enforced transitions and auto-start timing
4. **Schema Validator** — Pre-loads Draft 2020-12 JSON Schemas and validates all payloads before publishing
5. **MQTT Publisher** — Async wrapper around paho-mqtt with auto-reconnect and retained message support
6. **REST API** — FastAPI application for simulator monitoring and control

See [Architecture.md](Architecture.md) for detailed component breakdown and [FlowDiagram.md](FlowDiagram.md) for visual sequence diagrams.

---

## Development Roadmap

| Phase | Description | Status |
|-------|-------------|--------|
| 1-10 | Core implementation, schemas, engine, API, Docker, docs | Completed |
| 11 | Testing & Quality Assurance (unit, integration, e2e) | Planned |
| 12 | Advanced Features (count/KPI, OPC UA, dashboard, metrics) | Planned |

See [Development_Phases.md](Development_Phases.md) for the complete roadmap.

---

## Documentation

| Document | Description |
|----------|-------------|
| [Product_Requirement_Document.md](Product_Requirement_Document.md) | Comprehensive product requirements and specifications |
| [Architecture.md](Architecture.md) | Detailed component architecture and data flows |
| [FlowDiagram.md](FlowDiagram.md) | Visual sequence diagrams (Mermaid) |
| [Development_Phases.md](Development_Phases.md) | Development roadmap and milestones |

---

## License

This project is open source under the MIT License.

## Author

**Nimish Nirmal** — Systems Engineering
