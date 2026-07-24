# unified-namespace-schemas

An open-source, configurable telemetry simulator and schema definition suite for Unified Namespace (UNS) architectures. It models industrial asset hierarchies, operational state changes, and real-time telemetry to test MQTT brokers, SCADA/MES platforms, and cloud analytics pipelines.

## Overview

Unlike static payload generators, this project simulates industrial operations in real time. It utilizes configurable topology structures based on ISA-95 standards, physics calculation models, state machine transitions, and a control interface for manual state changes and fault injection.

### Key Capabilities

* **ISA-95 Topic Tree:** Automatically generates MQTT topic hierarchies using the standard `{enterprise}/{site}/{area}/{line}/{cell}/{asset}/{messageType}` pattern.
* **YAML Topology Configuration:** Define enterprise structures, equipment cells, and asset profiles in a single configuration file.
* **State Machine & Physics Engine:** Models asset operational states (`STOPPED`, `STARTING`, `RUNNING`, `FAULT`) alongside continuous operational metrics (temperature, vibration, pressure, speed).
* **Control & Fault Injection API:** HTTP API to trigger operational state transitions and inject condition faults (over-temperature, bearing wear, E-stops).
* **Schema Validation:** Formats and validates payloads against strict JSON Schema specifications for `asset`, `state`, `edge`, and `alert` message types.
* **Turnkey Deployment:** Ready-to-use Docker environment alongside standard MQTT brokers (e.g., EMQX) and time-series backends.
