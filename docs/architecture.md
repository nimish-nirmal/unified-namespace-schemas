# Architecture Overview

This document describes the high-level system architecture, component interactions, and data flows in the UNS Telemetry Simulator.

---

## System Architecture

```mermaid
graph TB
    subgraph "UNS Telemetry Simulator"
        subgraph "Core Engines"
            TOPO[Topology Engine<br/>YAML → Node Tree]
            PHYS[Physics Engine<br/>1s tick, thermal dynamics]
            SM[State Machine<br/>STOPPED→STARTING→RUNNING→FAULT]
        end
        
        subgraph "Orchestration"
            ENGINE[Simulator Engine<br/>Orchestrator]
        end
        
        subgraph "Output Layer"
            VAL[Schema Validator<br/>JSON Schema]
            MQTT[MQTT Publisher<br/>paho-mqtt, QoS 0/1]
            API[REST API<br/>FastAPI]
            LEGACY[Legacy Protocol Simulator<br/>Modbus TCP, OPC-UA]
        end
        
        TOPO --> ENGINE
        PHYS --> ENGINE
        SM --> ENGINE
        ENGINE --> VAL
        ENGINE --> MQTT
        ENGINE --> API
        ENGINE --> LEGACY
        LEGACY --> MQTT
    end
    
    MQTT -->|MQTT Publish| BROKER[MQTT Broker<br/>EMQX/Mosquitto]
    BROKER -->|Subscribers| CONSUMERS[UNS Consumers<br/>Ignition, Node-RED, Grafana]
    
    style ENGINE fill:#f9f,stroke:#333,stroke-width:2px
    style MQTT fill:#bbf,stroke:#333,stroke-width:2px
```

---

## Component Interactions

### 1. Topology Engine

**Responsibility:** Load ISA-95 hierarchy from YAML and provide topic resolution.

**Inputs:**
- `config/plant_topology.yaml`

**Outputs:**
- `TopologyTree` with all assets
- MQTT topic strings for each asset/message type

**Interactions:**
- Read by `SimulatorEngine` at startup
- Used by `SimulatorEngine` to resolve MQTT topics

---

### 2. Physics Engine

**Responsibility:** Simulate sensor values with thermal dynamics and noise.

**Inputs:**
- `config/physics_profiles.yaml`
- Current asset state (running/stopped)
- Fault conditions

**Outputs:**
- Sensor readings (temperature, vibration, pressure, etc.)

**Interactions:**
- Called by `SimulatorEngine._tick_cycle()` every 1 second
- Receives state updates from `StateMachine` via callbacks

---

### 3. State Machine

**Responsibility:** Manage asset operational lifecycle.

**Inputs:**
- Current state
- Target state
- Trigger reason

**Outputs:**
- State transitions (STOPPED → STARTING → RUNNING → FAULT)
- Callbacks on state change

**Interactions:**
- Created by `SimulatorEngine.initialize_assets()`
- Triggers physics updates via `_on_state_transition` callback
- Triggers MQTT state message publishes

---

### 4. Simulator Engine

**Responsibility:** Orchestrate all subsystems and coordinate the main loop.

**Inputs:**
- Topology tree
- Physics profiles
- Schema validator
- MQTT publisher

**Outputs:**
- MQTT messages (birth certificates, state transitions, edge telemetry, alerts)
- Legacy protocol messages (Modbus TCP, OPC-UA)

**Interactions:**
- Coordinates all other components
- Runs main tick loop at 1Hz
- Publishes to MQTT via `MqttPublisher`
- Validates payloads via `SchemaValidator`
- Publishes legacy protocol data via `LegacyProtocolSimulator`

---

### 5. Schema Validator

**Responsibility:** Validate all published payloads against JSON Schemas.

**Inputs:**
- `schemas/*.json` (Draft 2020-12)
- Payload dictionaries

**Outputs:**
- Validation errors (if any)

**Interactions:**
- Called by `SimulatorEngine` before every publish
- Logs errors without interrupting simulation

---

### 6. MQTT Publisher

**Responsibility:** Publish validated messages to MQTT broker.

**Inputs:**
- Topic strings
- Payload dictionaries
- QoS level

**Outputs:**
- MQTT messages to broker

**Interactions:**
- Used by `SimulatorEngine` for all MQTT publishes
- Auto-reconnects on connection loss
- Signals connection state via `threading.Event`

---

### 6b. Legacy Protocol Simulator

**Responsibility:** Simulate data from legacy industrial systems (PLCs, SCADA, OPC-UA servers) bridged into UNS.

**Inputs:**
- Physics sensor readings
- Asset topology context

**Outputs:**
- Modbus TCP register mappings (unit_id, register, function_code, data_type, scale_factor)
- OPC-UA node identifiers (ns, node_id, data_type)
- Validated legacy payloads published to `.../legacy/{protocol}/{sensor_name}`

**Interactions:**
- Used by `SimulatorEngine` on every tick for RUNNING assets
- Reads sensor values from `PhysicsInstance`
- Validates payloads against `legacy.json` schema
- Publishes via `MqttPublisher`

---

### 7. REST API Server

**Responsibility:** Provide HTTP endpoints for monitoring and control.

**Inputs:**
- HTTP requests
- Asset registry (from `SimulatorEngine`)

**Outputs:**
- JSON responses
- State transition commands

**Interactions:**
- Reads asset state from `SimulatorEngine`
- Triggers state transitions via `StateMachine`
- Injects faults via `PhysicsInstance`

---

## Data Flow

### Startup Flow

```mermaid
flowchart TD
    Start[Start Application] --> Load[Load YAML Configs]
    Load --> Init[Initialize Subsystems]
    Init --> MQTT[Wait for MQTT]
    MQTT --> Birth[Publish Birth Certificates]
    Birth --> Auto[Auto-start Assets]
    Auto --> Services[Start Services]
    
    Load -->|1| Topo[plant_topology.yaml<br/>→ TopologyTree]
    Load -->|2| Phys[physics_profiles.yaml<br/>→ Dict[profile_name, config]]
    
    Init -->|3| Validator[SchemaValidator<br/>loads 4 JSON schemas]
    Init -->|4| Mqtt[MqttPublisher<br/>starts network thread]
    Init -->|5| Engine[SimulatorEngine<br/>creates 22 state machines]
    
    MQTT -->|6| Retry[Retry connection<br/>15 attempts]
    MQTT -->|7| Verify[Verify stability]
    MQTT -->|8| Test[Proof-of-life test]
    
    Birth -->|9| Retained[22 retained MQTT messages<br/>asset metadata]
    
    Auto -->|10| Starting[All assets: STOPPED → STARTING]
    Auto -->|11| Running[After 3s: STARTING → RUNNING]
    
    Services -->|12| API[FastAPI server<br/>port 8000]
    Services -->|13| Tick[Main tick loop<br/>1Hz]
```

### Tick Flow (1 second)

```mermaid
flowchart TD
    Start[Tick Start] --> Physics[PhysicsEngine.step dt=1.0]
    Physics --> Sensors[For Each Sensor]
    Sensors --> Check[Check Thresholds]
    Check --> End[Tick End]
    
    Physics -->|1| RPM[Update RPM<br/>ramp to target]
    Physics -->|2| Temp[Update temperature<br/>thermal dynamics]
    Physics -->|3| Fault[Apply fault effects<br/>if any]
    Physics -->|4| Noise[Generate sensor readings<br/>with noise]
    
    Sensors -->|5| Build[Build edge payload]
    Sensors -->|6| Validate[Validate against<br/>edge schema]
    Sensors -->|7| Resolve[Resolve MQTT topic]
    Sensors -->|8| Publish[Publish to MQTT]
    
    Check -->|9| Alert[Publish alert if<br/>temperature exceeds limits]
```

### Shutdown Flow

```mermaid
flowchart TD
    Signal[SIGINT/SIGTERM received] --> Event[Set shutdown_event]
    Event --> StopEngine[Stop Engine]
    StopEngine --> StopMQTT[Stop MQTT]
    StopMQTT --> StopAPI[Stop API Server]
    StopAPI --> Exit[Exit Cleanly]
    
    StopEngine -->|1| Flag[Set _shutdown flag]
    StopEngine -->|2| Transition[Transition all assets<br/>RUNNING → STOPPED]
    StopEngine -->|3| Wait[Wait for pending publishes<br/>0.5s]
    
    StopMQTT -->|4| Disconnect[Disconnect from broker]
    
    StopAPI -->|5| ExitFlag[Set should_exit = True]
```

---

## Message Types

### Birth Certificate (`asset`)

**When:** Once at startup  
**Retained:** Yes  
**Content:** Asset metadata (ID, name, type, manufacturer, location)

```
Topic: {prefix}/{site}/{area}/{line}/{cell}/{asset_id}/asset
```

---

### State Transition (`state`)

**When:** On every state change  
**Retained:** No  
**Content:** Current state, previous state, trigger

```
Topic: {prefix}/{site}/{area}/{line}/{cell}/{asset_id}/state
```

---

### Edge Telemetry (`edge`)

**When:** Every tick (1Hz) for RUNNING assets  
**Retained:** No  
**Content:** Sensor name, value, unit, quality, metadata

```
Topic: {prefix}/{site}/{area}/{line}/{cell}/{asset_id}/edge/{sensor_name}
```

---

### Alert (`alert`)

**When:** Threshold violation or fault injection  
**Retained:** No  
**Content:** Severity, alarm code, message, threshold bounds

```
Topic: {prefix}/{site}/{area}/{line}/{cell}/{asset_id}/alert
```

---

### Legacy Protocol (`legacy`)

**When:** Every tick (1Hz) for RUNNING assets  
**Retained:** No  
**Content:** Protocol address mapping, sensor value, gateway metadata

```
Topic: {prefix}/{site}/{area}/{line}/{cell}/{asset_id}/legacy/{protocol}/{sensor_name}
Protocols: modbus, opcua
```

---

## Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Language | Python 3.11+ | Core runtime |
| Async Runtime | AsyncIO | Concurrency |
| MQTT Client | paho-mqtt v2.0+ | Message publishing |
| Schema Validation | jsonschema | Payload validation |
| Config Parsing | PyYAML | YAML configs |
| REST API | FastAPI | HTTP endpoints |
| ASGI Server | uvicorn | API server |
| Data Validation | pydantic | Request/response models |
| Env Config | python-dotenv | .env file loading |

---

## Design Patterns

### Application Factory

The REST API uses the application factory pattern for testability:

```python
def create_app(asset_registry, simulator_engine):
    app = FastAPI()
    # Register routes
    return app
```

### Callback-Based State Machine

State transitions trigger callbacks for side effects:

```python
sm = StateMachine(on_transition=on_transition_callback)
```

### Thread-Safe Signaling

Cross-thread communication via `threading.Event`:

```python
# Paho network thread
self._connected_event.set()

# AsyncIO event loop
await loop.run_in_executor(None, self._connected_event.wait)
```

### Graceful Shutdown

Coordinated shutdown using `asyncio.Event`:

```python
shutdown_event = asyncio.Event()
# All tasks watch shutdown_event
```

---

## Scalability

### Current Capacity

- **Assets:** 22 (configurable)
- **Message rate:** ~100 messages/second (22 assets × 3-4 sensors)
- **CPU:** ~5% per core
- **Memory:** ~100MB total

### Scaling Limits

| Assets | CPU | Memory | Messages/sec |
|--------|-----|--------|--------------|
| 22 | 5% | 100MB | ~100 |
| 100 | 15% | 300MB | ~500 |
| 500 | 50% | 1.5GB | ~2500 |

### Bottlenecks

1. **MQTT broker** — Single broker can handle ~10K messages/sec
2. **Physics engine** — ~0.1ms per asset per tick
3. **Network I/O** — Depends on broker proximity

---

## Extensibility

### Adding New Message Types

1. Create JSON schema in `schemas/`
2. Register in `SchemaValidator`
3. Add publish method in `SimulatorEngine`
4. Trigger from state machine or physics engine

### Adding New Asset Types

1. Add physics profile in `config/physics_profiles.yaml`
2. Add asset in `config/plant_topology.yaml`
3. No code changes required

### Adding New Sensors

1. Add sensor to physics profile
2. Update edge schema if needed
3. Physics engine automatically publishes new sensors

---

## Security Considerations

### Current (Development)

- No authentication
- No encryption
- Open CORS
- No rate limiting

### Production Recommendations

- Enable MQTT authentication (username/password or TLS client certs)
- Use TLS for MQTT connections
- Add API key authentication
- Implement rate limiting
- Enable CORS for specific origins
- Use HTTPS for API
- Add request logging and audit trails

---

## Future Enhancements

1. **Historical data storage** — Time-series database (InfluxDB, TimescaleDB)
2. **Prometheus metrics** — Expose metrics for monitoring
3. **Grafana dashboards** — Pre-built visualization dashboards
4. **OPC UA support** — Native OPC UA protocol adapter
5. **MQTT Sparkplug B** — Sparkplug B payload format
6. **Digital twin integration** — Azure Digital Twins, AWS IoT TwinMaker
7. **Edge deployment** — Docker Edge runtime for on-premise deployment
8. **Multi-tenancy** — Support multiple enterprises in one deployment