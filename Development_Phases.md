# Development Phases: Unified Namespace Schemas

## Phase Overview

| Phase | Name | Duration | Dependencies | Status |
|-------|------|----------|--------------|--------|
| 1 | Foundation & Core Schema Definitions | 2 weeks | None | Completed |
| 2 | Configuration & Topology Engine | 1 week | Phase 1 | Completed |
| 3 | Physics Simulation Engine | 2 weeks | Phase 2 | Completed |
| 4 | State Machine & Lifecycle Management | 1 week | Phase 3 | Completed |
| 5 | Schema Validation & Formatting | 1 week | Phase 1 | Completed |
| 6 | MQTT Publishing Layer | 1 week | Phase 5 | Completed |
| 7 | REST Control API | 1 week | Phase 4 | Completed |
| 8 | Integration & Main Entry Point | 1 week | Phases 2-7 | Completed |
| 9 | Docker Deployment & Infrastructure | 1 week | Phase 8 | Completed |
| 10 | Documentation & Developer Experience | 1 week | Phase 9 | Completed |
| 11 | Testing & Quality Assurance | 2 weeks | Phases 1-9 | Planned |
| 12 | Advanced Features & Extensions | 3 weeks | Phase 11 | Planned |

---

## Phase 1: Foundation & Core Schema Definitions

**Duration**: 2 weeks
**Status**: Completed

### Objectives
- Establish repository structure and Python project scaffolding
- Define all JSON Schema files for UNS message payloads
- Set up dependency management with requirements.txt

### Deliverables
| File | Purpose |
|------|---------|
| `requirements.txt` | Python dependency manifest |
| `.gitignore` | Version control exclusions |
| `schemas/asset.json` | Asset birth certificate schema |
| `schemas/state.json` | Operational state transition schema |
| `schemas/edge.json` | Edge telemetry sensor data schema |
| `schemas/alert.json` | Alert and incident notification schema |

### Success Criteria
- All schemas validate against Draft 2020-12 meta-schema
- Required fields enforce mandatory data completeness
- Enum constraints restrict state and quality values to valid options

---

## Phase 2: Configuration & Topology Engine

**Duration**: 1 week
**Status**: Completed

### Objectives
- Define YAML-based configuration file formats for plant topology
- Build topology engine to load, parse, and construct in-memory tree

### Deliverables
| File | Purpose |
|------|---------|
| `config/plant_topology.yaml` | ISA-95 enterprise hierarchy definition |
| `config/physics_profiles.yaml` | Physics simulation profiles with sensor configs |
| `src/engine/topology.py` | Topology tree builder and topic resolver |

### Success Criteria
- YAML topology loads into dataclass-based node tree
- All assets are discoverable by asset ID (O(n) lookup)
- Topic resolution produces correct UNS paths: `{enterprise}/{site}/{area}/{line}/{cell}/{asset}/{messageType}`
- Topic resolution supports optional sensor name suffix for edge telemetry

---

## Phase 3: Physics Simulation Engine

**Duration**: 2 weeks
**Status**: Completed

### Objectives
- Implement 1-second differential physics simulation
- Model thermal dynamics with exponential heat/cool behavior
- Support configurable sensor channels with Gaussian noise injection
- Implement fault injection mechanics for bearing_wear, overheat, cavitation

### Deliverables
| File | Purpose |
|------|---------|
| `src/engine/physics.py` | SensorChannel and PhysicsInstance classes, profile loader |

### Key Algorithms
- **Thermal**: `temp += (target - temp) * rate * dt` — exponential approach to target
- **RPM Ramp**: `rpm += (target - rpm) * min(1.0, dt * 0.1)` — smooth acceleration/deceleration
- **Noise**: `value = random.gauss(raw, std_dev)` — Gaussian sensor noise
- **Fault Effects**: Distinct per fault type (overheat: +2°C/tick, bearing_wear: vibration ramp, cavitation: pressure oscillation)

### Success Criteria
- Temperature rises exponentially when running, cools when stopped
- RPM ramps smoothly between 0 and target speed
- Sensor values include Gaussian noise per profile specification
- Fault conditions produce distinct, measurable effects on telemetry

---

## Phase 4: State Machine & Lifecycle Management

**Duration**: 1 week
**Status**: Completed

### Objectives
- Implement finite state machine with ISA-95 operational states
- Enforce valid transition rules between states
- Support automatic transitions (STARTING -> RUNNING after delay)
- Provide callback mechanism for state change notifications

### Deliverables
| File | Purpose |
|------|---------|
| `src/engine/state_machine.py` | AssetState enum, StateMachine class with async transitions |

### State Transitions
| From | To | Condition |
|------|----|-----------|
| STOPPED | STARTING | Manual or auto-start command |
| STOPPED | MAINTENANCE | Maintenance mode request |
| STARTING | RUNNING | Automatic after delay (default 3s) |
| STARTING | FAULT | Fault condition detected |
| STARTING | STOPPED | Abort command |
| RUNNING | FAULT | Fault condition detected |
| RUNNING | STOPPED | Stop command |
| RUNNING | MAINTENANCE | Maintenance request |
| FAULT | STOPPED | Fault acknowledge/reset |
| FAULT | MAINTENANCE | Maintenance request |
| MAINTENANCE | STOPPED | Maintenance complete |

### Success Criteria
- Invalid transitions return False, valid transitions execute fully
- Auto-start transitions RUNNING after configured delay
- Callback fires on every transition with asset_id, old_state, new_state, trigger
- Fault injection works from RUNNING and STARTING states only

---

## Phase 5: Schema Validation & Formatting

**Duration**: 1 week
**Status**: Completed

### Objectives
- Pre-load all JSON Schema files at startup
- Validate all payloads before MQTT publishing
- Handle validation errors gracefully without crashing

### Deliverables
| File | Purpose |
|------|---------|
| `src/formatters/validator.py` | SchemaValidator class with pre-loaded Draft 2020-12 validators |

### Success Criteria
- All schemas loaded and compiled at initialization
- Validation returns list of error strings (empty = valid)
- Unknown schema names produce warning but no crash
- Validation failures logged without interrupting execution loop

---

## Phase 6: MQTT Publishing Layer

**Duration**: 1 week
**Status**: Completed

### Objectives
- Implement async-compatible MQTT publisher with paho-mqtt v2.0+
- Support environment variable configuration
- Automatic reconnection on connection loss
- Retained message support for birth certificates

### Deliverables
| File | Purpose |
|------|---------|
| `src/publishers/mqtt_client.py` | MqttPublisher class with async publish interface |

### Environment Variable Configuration
| Variable | Default | Description |
|----------|---------|-------------|
| `MQTT_HOST` | localhost | Broker hostname |
| `MQTT_PORT` | 1883 | Broker port |
| `MQTT_USER` | "" | Authentication username |
| `MQTT_PASSWORD` | "" | Authentication password |
| `MQTT_QOS` | 1 | Quality of Service (0 or 1) |
| `MQTT_CLIENT_ID` | uns-simulator | MQTT client identifier |
| `MQTT_KEEPALIVE` | 60 | Keepalive interval in seconds |

### Success Criteria
- Connects to MQTT broker asynchronously without blocking
- Publishes JSON-encoded messages to specified topics
- Automatically reconnects on connection loss
- Birth certificates published with retain flag
- Graceful degradation if broker is unreachable

---

## Phase 7: REST Control API

**Duration**: 1 week
**Status**: Completed

### Objectives
- Implement FastAPI application with control endpoints
- Support asset state inspection and manipulation
- Enable fault injection via HTTP API

### Deliverables
| File | Purpose |
|------|---------|
| `src/api/server.py` | FastAPI application factory with endpoint definitions |

### API Endpoints
| Method | Path | Description | Request Body | Response |
|--------|------|-------------|--------------|----------|
| GET | /health | Health check | - | {status, total_assets, running_assets, faulted_assets} |
| GET | /api/v1/assets | List all assets | - | {asset_id: {name, type, state, physics}} |
| POST | /api/v1/assets/{id}/state | Force state transition | {target_state, trigger} | {asset_id, previous_state, current_state} |
| POST | /api/v1/assets/{id}/inject-fault | Inject fault | {fault_type, fault_code} | {asset_id, fault_type, state_transitioned} |

### Success Criteria
- All endpoints return correct HTTP status codes
- Invalid state transitions return 409 Conflict
- Unknown asset IDs return 404 Not Found
- API documentation auto-generated at /docs

---

## Phase 8: Integration & Main Entry Point

**Duration**: 1 week
**Status**: Completed

### Objectives
- Integrate all subsystems into a cohesive application
- Implement main async event loop coordinating physics ticks, validation, publishing
- Start FastAPI server concurrently with simulation engine
- Implement graceful shutdown handling

### Deliverables
| File | Purpose |
|------|---------|
| `src/main.py` | Application entry point with SimulatorEngine class and async main() |

### Startup Sequence
1. Configure logging
2. Load topology from YAML
3. Load physics profiles from YAML
4. Initialize schema validator
5. Connect MQTT publisher
6. Create SimulatorEngine and initialize all asset instances
7. Create FastAPI application
8. Publish birth certificates
9. Auto-start all assets
10. Run tick loop and API server concurrently

### Success Criteria
- All subsystems initialize in correct order
- Birth certificates published for all assets on startup
- All assets auto-start and transition to RUNNING
- Tick loop runs at configurable interval (default 1s)
- Engine and API run concurrently without blocking each other
- SIGINT/SIGTERM triggers graceful shutdown

---

## Phase 9: Docker Deployment & Infrastructure

**Duration**: 1 week
**Status**: Completed

### Objectives
- Create Dockerfile for simulator engine
- Create Docker Compose configuration with EMQX broker
- Document deployment procedures

### Deliverables
| File | Purpose |
|------|---------|
| `docker/Dockerfile` | Container image definition |
| `docker/docker-compose.yml` | Multi-service deployment with EMQX |

### Architecture
- EMQX broker exposed on ports 1883 (MQTT), 8083 (WS), 18083 (Dashboard)
- Simulator engine depends on healthy EMQX before starting
- Config and schema directories mounted as volumes for hot-reload
- Environment variables configure MQTT, API, and logging settings

### Success Criteria
- `docker compose up` starts both services and establishes MQTT connection
- Simulator publishes telemetry visible in EMQX dashboard
- REST API accessible on port 8000

---

## Phase 10: Documentation & Developer Experience

**Duration**: 1 week
**Status**: Completed

### Deliverables
| File | Purpose |
|------|---------|
| `README.md` | Project overview, quick start, and usage |
| `Product_Requirement_Document.md` | Comprehensive product requirements |
| `Architecture.md` | Component breakdown and architecture |
| `FlowDiagram.md` | Visual sequence diagrams (Mermaid) |
| `Development_Phases.md` | Development roadmap |

### Success Criteria
- README provides clear quick start for Docker and local development
- Architecture document explains all subsystems and data flows
- Flow diagrams illustrate key operational sequences
- Development Phases document tracks complete project roadmap

---

## Phase 11: Testing & Quality Assurance (Planned)

**Duration**: 2 weeks
**Status**: Planned

### Objectives
- Unit tests for all engine components
- Integration tests for end-to-end flows
- Schema validation test cases
- Performance benchmarks

### Test Suites Planned
- `tests/test_topology.py` — Topology loading, asset lookup, topic resolution
- `tests/test_physics.py` — Thermal dynamics, noise, fault effects
- `tests/test_state_machine.py` — Valid/invalid transitions, auto-start, fault injection
- `tests/test_validator.py` — Schema loading, valid/invalid payloads
- `tests/test_api.py` — All HTTP endpoints with mocked engine
- `tests/test_e2e.py` — Full simulation cycle with MQTT broker (testcontainers)

---

## Phase 12: Advanced Features & Extensions (Planned)

**Duration**: 3 weeks
**Status**: Planned

### Planned Features
- **Count/KPI Message Types**: Production counters, OEE calculations, and key performance indicators
- **EMA-based Signal Smoothing**: Exponential moving average filtering for realistic sensor readings
- **Advanced Fault Scenarios**: Cascading failures, intermittent faults, drift conditions
- **OPC UA Gateway**: Optional OPC UA server interface for industrial protocol compatibility
- **Web Dashboard**: Real-time dashboard with WebSocket updates and historical data visualization
- **Multi-Site Support**: Federation across multiple enterprises and sites
- **Metric Export**: Prometheus metrics endpoint for observability stack integration
- **Configuration Hot-Reload**: Dynamic topology and profile updates without restart