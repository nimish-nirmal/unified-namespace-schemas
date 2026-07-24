# Unified Namespace Schemas — Documentation

This directory contains detailed documentation for every component of the UNS Telemetry Simulator.

---

## Documentation Index

### Core Architecture
- [Architecture Overview](architecture.md) — System design, data flows, and component interactions
- [Topic Hierarchy](topic-hierarchy.md) — MQTT topic structure and naming conventions
- [Configuration Guide](configuration.md) — YAML configs, environment variables, and multi-plant setups

### Component Documentation
- [Topology Engine](topology-engine.md) — `src/engine/topology.py` ISA-95 tree builder
- [Physics Engine](physics-engine.md) — `src/engine/physics.py` sensor simulation
- [State Machine](state-machine.md) — `src/engine/state_machine.py` asset lifecycle
- [Schema Validator](schema-validator.md) — `src/formatters/validator.py` JSON Schema validation
- [MQTT Publisher](mqtt-publisher.md) — `src/publishers/mqtt_client.py` async MQTT client
- [REST API Server](rest-api.md) — `src/api/server.py` FastAPI control endpoints
- [Main Application](main-application.md) — `src/main.py` entry point and orchestration

### Operations
- [Deployment Guide](deployment.md) — Docker Compose, environment setup, production tips
- [CI/CD Pipeline](ci-cd.md) — GitHub Actions workflow explanation
- [Troubleshooting](troubleshooting.md) — Common issues and solutions

### Extending the Simulator
- [Adding Multiple Plants](multi-plant.md) — How to configure Plant-02, Plant-03, etc.
- [Custom Physics Profiles](custom-profiles.md) — Creating new asset simulation profiles
- [Custom Schemas](custom-schemas.md) — Extending JSON Schema definitions

---

## Quick Links

| Document | Purpose |
|----------|---------|
| [Product_Requirement_Document.md](../Product_Requirement_Document.md) | Full product requirements |
| [Architecture.md](../Architecture.md) | High-level architecture |
| [FlowDiagram.md](../FlowDiagram.md) | Mermaid sequence diagrams |
| [Development_Phases.md](../Development_Phases.md) | Development roadmap |
| [README.md](../README.md) | Project overview and quick start |