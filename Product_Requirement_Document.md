# Product Requirement Document: Unified Namespace Schemas

## Document Control

| Attribute | Value |
|-----------|-------|
| **Product Name** | Unified Namespace Schemas (UNS Schemas) |
| **Version** | 1.0.0 |
| **Status** | Draft |
| **Author** | Systems Engineering Team |

---

## 1. Executive Summary

Unified Namespace Schemas is an open-source, configurable telemetry simulator and JSON Schema specification engine for Unified Namespace (UNS) architectures in industrial environments. The system models industrial enterprise hierarchies based on the ISA-95 standard, operational state machines, real-time physical telemetry, and fault conditions, publishing validated messages to an MQTT broker.

The product addresses the challenge of testing and validating MQTT-based Unified Namespace implementations without requiring access to physical industrial equipment. By simulating realistic industrial asset behavior—including thermal dynamics, vibration profiles, pressure variations, and operational state transitions—the system enables engineers to develop and test SCADA systems, MES platforms, cloud analytics pipelines, and IIoT dashboards in a controlled, repeatable environment.

---

## 2. Product Scope

### 2.1 In Scope

- Configurable ISA-95 enterprise topology definition via YAML configuration files
- Physics-based simulation of industrial asset telemetry (temperature, vibration, pressure, speed)
- Operational state machine management (STOPPED, STARTING, RUNNING, FAULT, MAINTENANCE)
- JSON Schema validation for all published message types (asset, state, edge, alert, count, kpi)
- MQTT publishing with automated topic resolution based on topology hierarchy
- REST API for simulator control: health checks, asset inspection, state transitions, and fault injection
- Docker-based turnkey deployment with EMQX MQTT broker
- Schema validation that gracefully handles errors without interrupting the simulation loop

### 2.2 Out of Scope

- Persistent storage or time-series database integration
- MQTT subscriber functionality (the system is a publisher only)
- Authentication and authorization for the REST API
- User interface or web dashboard (beyond the auto-generated FastAPI docs)
- Real hardware integration or OPC UA gateway functionality
- Multi-site or multi-enterprise federation

---

## 3. Functional Requirements

### 3.1 Topology Configuration

| ID | Requirement | Priority |
|----|------------|----------|
| FR-01 | The system shall load a YAML-based topology file defining the enterprise hierarchy | High |
| FR-02 | The topology shall follow the ISA-95 structure: enterprise, site, area, line, cell, asset | High |
| FR-03 | Each asset shall specify an ID, name, type, physics profile reference, publish interval, and metadata | High |
| FR-04 | The system shall construct an in-memory node tree from the YAML configuration at startup | High |
| FR-05 | The system shall resolve full MQTT topic strings for any asset and message type using the hierarchy | High |

### 3.2 Physics Simulation

| ID | Requirement | Priority |
|----|------------|----------|
| FR-06 | The system shall load physics simulation profiles from a YAML configuration file | High |
| FR-07 | Each profile shall define baseline operating parameters, operating limits, thermal dynamics, and sensor definitions | High |
| FR-08 | The physics engine shall compute 1-second differential steps for sensor values | High |
| FR-09 | Temperature shall follow exponential heat buildup when the asset is running | High |
| FR-10 | Temperature shall follow exponential cooling when the asset is stopped | High |
| FR-11 | Sensor values shall include Gaussian noise based on the profile specifications | Medium |
| FR-12 | RPM shall ramp smoothly between stopped and target speed | Medium |
| FR-13 | Vibration levels shall increase proportionally with RPM | Medium |
| FR-14 | Pressure readings shall correlate with RPM and exhibit instability during cavitation faults | Medium |

### 3.3 State Machine

| ID | Requirement | Priority |
|----|------------|----------|
| FR-15 | The system shall implement a finite state machine with states: STOPPED, STARTING, RUNNING, FAULT, MAINTENANCE | High |
| FR-16 | Valid transitions shall be enforced (e.g., STOPPED can transition to STARTING, not directly to RUNNING) | High |
| FR-17 | Transitioning to STARTING shall automatically transition to RUNNING after a configurable delay | High |
| FR-18 | The state machine shall invoke a callback on every state transition for message publishing | High |
| FR-19 | Fault injection shall be supported from RUNNING or STARTING states | High |

### 3.4 Schema Validation

| ID | Requirement | Priority |
|----|------------|----------|
| FR-20 | The system shall pre-load all JSON Schema files at startup | High |
| FR-21 | All published messages shall be validated against their corresponding schema before publishing | High |
| FR-22 | Validation errors shall be logged without interrupting the execution loop | High |
| FR-23 | The system shall support Draft 2020-12 JSON Schema | High |

### 3.5 MQTT Publishing

| ID | Requirement | Priority |
|----|------------|----------|
| FR-24 | The system shall publish messages to an MQTT broker using the paho-mqtt library | High |
| FR-25 | MQTT connection parameters shall be configurable via environment variables | High |
| FR-26 | The publisher shall support automatic reconnection on connection loss | High |
| FR-27 | Birth certificate messages shall be published with the retain flag | Medium |
| FR-28 | Edge telemetry messages shall be published per-sensor on individual topics | High |

### 3.6 REST API

| ID | Requirement | Priority |
|----|------------|----------|
| FR-29 | The system shall expose a FastAPI-based REST API on port 8000 | High |
| FR-30 | GET /health shall return system health status and asset counts | High |
| FR-31 | GET /api/v1/assets shall return all assets with their current state and physics status | High |
| FR-32 | POST /api/v1/assets/{id}/state shall force a state transition | High |
| FR-33 | POST /api/v1/assets/{id}/inject-fault shall inject a fault condition | High |

---

## 4. Non-Functional Requirements

| ID | Requirement | Target |
|----|------------|--------|
| NFR-01 | The system shall support a minimum of 100 simulated assets on a single node | Performance |
| NFR-02 | Physics engine tick interval shall be configurable, defaulting to 1 second | Performance |
| NFR-03 | The system shall gracefully handle MQTT broker unavailability (degraded mode) | Reliability |
| NFR-04 | All Python code shall target Python 3.11+ | Compatibility |
| NFR-05 | MQTT message payloads shall conform to published JSON Schemas | Interoperability |
| NFR-06 | The system shall run in Docker containers with EMQX as the default broker | Deployment |

---

## 5. Message Types and Topic Structure

### 5.1 Topic Hierarchy

```
{enterprise}/{site}/{area}/{line}/{cell}/{asset}/{messageType}
```

### 5.2 Supported Message Types

| Message Type | Schema | Description | Retained |
|-------------|--------|-------------|----------|
| asset | asset.json | Asset birth certificate | Yes |
| state | state.json | Operational state transition | No |
| edge | edge.json | High-frequency sensor telemetry | No |
| alert | alert.json | Alert and incident notifications | No |
| count | - | Production counters (planned) | No |
| kpi | - | Key performance indicators (planned) | No |

---

## 6. Technology Stack

| Component | Technology | Version |
|-----------|-----------|---------|
| Language | Python | 3.11+ |
| Async Runtime | AsyncIO | Standard Library |
| MQTT Client | paho-mqtt | 2.0+ |
| Schema Validation | jsonschema | 4.20+ |
| YAML Parsing | PyYAML | 6.0+ |
| REST Framework | FastAPI | 0.109+ |
| ASGI Server | uvicorn | 0.27+ |
| Data Validation | pydantic | 2.5+ |
| Container Engine | Docker | 24+ |
| MQTT Broker | EMQX | 5.6+ |
| Orchestration | Docker Compose | 2.24+ |