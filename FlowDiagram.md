# Flow Diagrams: Unified Namespace Schemas

This document provides visual sequence flowcharts using Mermaid syntax for the key operational flows in the UNS Telemetry Simulator.

---

## 1. Engine Startup Sequence

```mermaid
sequenceDiagram
    participant Main as src/main.py
    participant Topo as Topology Engine
    participant Phy as Physics Engine
    participant SM as State Machine
    participant Val as Schema Validator
    participant MQTT as MQTT Publisher
    participant API as FastAPI Server
    participant EMQX as MQTT Broker (EMQX)

    Main->>Topo: load_topology("config/plant_topology.yaml")
    Topo-->>Main: TopologyTree (22 assets)

    Main->>Phy: load_physics_profiles("config/physics_profiles.yaml")
    Phy-->>Main: Dict[str, Profile] (14 profiles)

    Main->>Val: SchemaValidator("schemas/")
    Val->>Val: Load asset.json, state.json, edge.json, alert.json
    Val-->>Main: Validator ready (4 schemas)

    Main->>MQTT: MqttPublisher()
    MQTT->>EMQX: connect_async(host, port)
    EMQX-->>MQTT: CONNACK
    MQTT-->>Main: Connected

    Main->>Main: SimulatorEngine(topology, profiles, validator, mqtt)
    Main->>Main: engine.initialize_assets()
    loop For each AssetNode
        Main->>Phy: PhysicsInstance(profile)
        Main->>SM: StateMachine(asset_id, STOPPED)
    end

    Main->>API: create_app(asset_registry)
    API-->>Main: FastAPI app

    Main->>Main: engine.run()
    Main->>Main: publish_all_birth_certificates()
    loop For each asset
        Main->>MQTT: publish_birth_certificate(topic, payload)
        MQTT->>EMQX: PUBLISH (retain=true)
    end

    Main->>SM: transition_to(STARTING, "auto_start")
    SM->>SM: Schedule auto-start timer (3s)

    par Concurrent Tasks
        Main->>Main: Enter tick loop (1s interval)
        Main->>API: uvicorn.Server.serve()
    end
```

---

## 2. 1-Second Tick Loop (Normal Operation)

```mermaid
sequenceDiagram
    participant Engine as SimulatorEngine
    participant Phy as PhysicsInstance
    participant Val as SchemaValidator
    participant MQTT as MqttPublisher
    participant EMQX as MQTT Broker

    rect rgb(240, 248, 255)
        Note over Engine,EMQX: Every 1 second tick cycle
    end

    Engine->>Engine: asyncio.sleep(1.0)

    loop For each RUNNING asset
        Engine->>Phy: step(dt=1.0)
        Phy->>Phy: Update temperature (heat/cool)
        Phy->>Phy: Ramp RPM toward target
        Phy->>Phy: Apply fault effects if active
        Phy-->>Engine: Dict{sensor: {value, unit}}

        loop For each sensor reading
            Engine->>Engine: Build edge telemetry payload
            Engine->>Val: validate_payload("edge", payload)
            alt Valid
                Engine->>MQTT: publish(topic, payload)
                MQTT->>EMQX: PUBLISH edge/sensor_name
            else Invalid
                Engine->>Engine: Log warning, skip publish
            end
        end

        Engine->>Phy: Check temperature >= max_temp_c
        alt Threshold Violated
            Engine->>Engine: Build alert payload
            Engine->>Val: validate_payload("alert", payload)
            alt Valid
                Engine->>MQTT: publish(topic, payload)
                MQTT->>EMQX: PUBLISH alert
            end
        end
    end

    rect rgb(240, 248, 255)
        Note over Engine,EMQX: Wait for remaining tick time
    end
    Engine->>Engine: Sleep until 1s elapsed since tick start
```

---

## 3. State Transition via REST API

```mermaid
sequenceDiagram
    participant Client as HTTP Client (curl/Postman)
    participant API as FastAPI /api/v1/assets/{id}/state
    participant SM as StateMachine
    participant Engine as SimulatorEngine
    participant MQTT as MqttPublisher
    participant EMQX as MQTT Broker

    Client->>API: POST /api/v1/assets/PUMP-101/state\n{"target_state": "STARTING", "trigger": "manual"}

    API->>SM: transition_to(STARTING, "manual")

    alt Invalid Transition
        SM-->>API: Return False
        API-->>Client: 409 Conflict
    else Valid Transition
        SM->>SM: Update state, cancel pending auto-start
        SM->>SM: Schedule auto-start timer (3s)
        SM->>Engine: on_transition callback
        SM-->>API: Return True

        par API Response
            API-->>Client: 200 OK\n{asset_id, previous_state, current_state}
        and State Publish
            Engine->>Engine: _publish_state_message(PUMP-101, STOPPED, STARTING, manual)
            Engine->>MQTT: publish(state topic, payload)
            MQTT->>EMQX: PUBLISH state
        and Auto-Start Timer
            Note over SM: 3 seconds later
            SM->>SM: _auto_start_delay()
            SM->>Engine: on_transition callback
            Engine->>Engine: _publish_state_message(PUMP-101, STARTING, RUNNING, auto_start_complete)
            Engine->>MQTT: publish(state topic, payload)
            MQTT->>EMQX: PUBLISH state
        end
    end
```

---

## 4. Fault Injection via REST API

```mermaid
sequenceDiagram
    participant Client as HTTP Client
    participant API as FastAPI /api/v1/assets/{id}/inject-fault
    participant SM as StateMachine
    participant Phy as PhysicsInstance
    participant Engine as SimulatorEngine
    participant MQTT as MqttPublisher
    participant EMQX as MQTT Broker

    Client->>API: POST /api/v1/assets/FILLER-01/inject-fault\n{"fault_type": "overheat", "fault_code": "OVERHEAT_001"}

    API->>Phy: inject_fault("overheat")
    Phy->>Phy: Set fault_active = True, fault_type = "overheat"
    Phy-->>API: OK

    API->>SM: inject_fault("OVERHEAT_001")

    alt Asset not in RUNNING/STARTING
        SM-->>API: Return False
        API-->>Client: 409 Conflict
    else Asset in RUNNING/STARTING
        SM->>SM: transition_to(FAULT, "fault_injection")
        SM->>Engine: on_transition callback
        SM-->>API: Return True

        par API Response
            API-->>Client: 200 OK\n{asset_id, fault_type, fault_code, state_transitioned}
        and State Publish
            Engine->>Engine: _publish_state_message(FILLER-01, RUNNING, FAULT, fault_injection)
            Engine->>MQTT: publish(state topic, payload)
            MQTT->>EMQX: PUBLISH state
        and Alert Publish
            Engine->>Engine: _publish_alert_message(FILLER-01, fault_injection)
            Engine->>MQTT: publish(alert topic, payload)
            MQTT->>EMQX: PUBLISH alert
        end
    end

    rect rgb(255, 240, 240)
        Note over Phy: Future tick loop iterations
    end
    Phy->>Phy: Temperature increases +2.0°C/tick (overheat effect)
    Phy->>Phy: Vibration/wear effects continue per fault type
```

---

## 5. MQTT Topic Hierarchy (Example)

```mermaid
graph TD
    root["{TOPIC_PREFIX}/Plant-01"]
    utilities["Utilities"]
    packaging["Packaging"]
    assembly["Assembly"]
    warehouse["Warehouse"]
    cooling["CoolingSystem"]
    compressed["CompressedAir"]
    steam["SteamSystem"]
    bottling1["BottlingLine-1"]
    bottling2["BottlingLine-2"]
    assembly1["AssemblyLine-1"]
    assembly2["AssemblyLine-2"]
    asrs["ASRS"]
    shipping["Shipping"]
    pumpA["PumpStation-A"]
    pumpB["PumpStation-B"]
    compHall["CompressorHall"]
    boiler["BoilerHouse"]
    fillCell["FillingCell"]
    labelCell["LabelingCell"]
    capCell["CappingCell"]
    fillCell2["FillingCell"]
    cartonCell["CartoningCell"]
    robotCell["RoboticCell"]
    weldCell["WeldingCell"]
    convCell["ConveyorCell"]
    inspCell["InspectionCell"]
    store1["StorageAisle-1"]
    dock1["Dock-1"]

    pump101["PUMP-101"]
    pump102["PUMP-102"]
    pump201["PUMP-201"]
    comp001["COMP-001"]
    comp002["COMP-002"]
    dryer001["DRYER-001"]
    blr001["BLR-001"]
    blr002["BLR-002"]
    filler01["FILLER-01"]
    label01["LABEL-01"]
    capper01["CAPPER-01"]
    filler02["FILLER-02"]
    carton01["CARTON-01"]
    robot01["ROBOT-01"]
    robot02["ROBOT-02"]
    weld001["WELD-001"]
    conv001["CONV-001"]
    conv002["CONV-002"]
    vision01["VISION-01"]
    asrs001["ASRS-001"]
    asrs002["ASRS-002"]
    stretch01["STRETCH-01"]

    edge["edge"]
    state["state"]
    asset["asset"]
    alert["alert"]

    root --> utilities
    root --> packaging
    root --> assembly
    root --> warehouse

    utilities --> cooling
    utilities --> compressed
    utilities --> steam
    cooling --> pumpA
    cooling --> pumpB
    compressed --> compHall
    steam --> boiler

    packaging --> bottling1
    packaging --> bottling2
    bottling1 --> fillCell
    bottling1 --> labelCell
    bottling1 --> capCell
    bottling2 --> fillCell2
    bottling2 --> cartonCell

    assembly --> assembly1
    assembly --> assembly2
    assembly1 --> robotCell
    assembly1 --> weldCell
    assembly2 --> convCell
    assembly2 --> inspCell

    warehouse --> asrs
    warehouse --> shipping
    asrs --> store1
    shipping --> dock1

    pumpA --> pump101
    pumpA --> pump102
    pumpB --> pump201
    compHall --> comp001
    compHall --> comp002
    compHall --> dryer001
    boiler --> blr001
    boiler --> blr002
    fillCell --> filler01
    labelCell --> label01
    capCell --> capper01
    fillCell2 --> filler02
    cartonCell --> carton01
    robotCell --> robot01
    robotCell --> robot02
    weldCell --> weld001
    convCell --> conv001
    convCell --> conv002
    inspCell --> vision01
    store1 --> asrs001
    store1 --> asrs002
    dock1 --> stretch01

    pump101 --> asset
    pump101 --> state
    pump101 --> edge
    pump101 --> alert
    filler01 --> asset
    filler01 --> state
    filler01 --> edge
    filler01 --> alert

    style root fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style utilities fill:#e1f5fe
    style packaging fill:#fff3e0
    style assembly fill:#f3e5f5
    style warehouse fill:#fce4ec
    style cooling fill:#b3e5fc
    style compressed fill:#b3e5fc
    style steam fill:#b3e5fc
    style bottling1 fill:#ffe0b2
    style bottling2 fill:#ffe0b2
    style assembly1 fill:#e1bee7
    style assembly2 fill:#e1bee7
    style asrs fill:#ffcdd2
    style shipping fill:#ffcdd2
    style pumpA fill:#81d4fa
    style pumpB fill:#81d4fa
    style compHall fill:#81d4fa
    style boiler fill:#81d4fa
    style fillCell fill:#81d4fa
    style labelCell fill:#81d4fa
    style capCell fill:#81d4fa
    style fillCell2 fill:#81d4fa
    style cartonCell fill:#81d4fa
    style robotCell fill:#ce93d8
    style weldCell fill:#ce93d8
    style convCell fill:#ce93d8
    style inspCell fill:#ce93d8
    style store1 fill:#ef9a9a
    style dock1 fill:#ef9a9a
    style pump101 fill:#4fc3f7,stroke-width:2px
    style pump102 fill:#4fc3f7,stroke-width:2px
    style pump201 fill:#4fc3f7,stroke-width:2px
    style comp001 fill:#4fc3f7,stroke-width:2px
    style comp002 fill:#4fc3f7,stroke-width:2px
    style dryer001 fill:#4fc3f7,stroke-width:2px
    style blr001 fill:#4fc3f7,stroke-width:2px
    style blr002 fill:#4fc3f7,stroke-width:2px
    style filler01 fill:#4fc3f7,stroke-width:2px
    style label01 fill:#4fc3f7,stroke-width:2px
    style capper01 fill:#4fc3f7,stroke-width:2px
    style filler02 fill:#4fc3f7,stroke-width:2px
    style carton01 fill:#4fc3f7,stroke-width:2px
    style robot01 fill:#4fc3f7,stroke-width:2px
    style robot02 fill:#4fc3f7,stroke-width:2px
    style weld001 fill:#4fc3f7,stroke-width:2px
    style conv001 fill:#4fc3f7,stroke-width:2px
    style conv002 fill:#4fc3f7,stroke-width:2px
    style vision01 fill:#4fc3f7,stroke-width:2px
    style asrs001 fill:#4fc3f7,stroke-width:2px
    style asrs002 fill:#4fc3f7,stroke-width:2px
    style stretch01 fill:#4fc3f7,stroke-width:2px
    style edge fill:#c8e6c9
    style state fill:#c8e6c9
    style asset fill:#c8e6c9
    style alert fill:#c8e6c9
```

---

## 6. Graceful Shutdown Sequence

```mermaid
sequenceDiagram
    participant OS as OS Signal (SIGINT/SIGTERM)
    participant EventLoop as AsyncIO Event Loop
    participant Engine as SimulatorEngine
    participant SM as StateMachine
    participant MQTT as MqttPublisher

    OS->>EventLoop: Signal received
    EventLoop->>Engine: shutdown()
    Engine->>Engine: Set _shutdown Event
    Engine->>SM: transition_to(STOPPED, "shutdown")
    SM-->>Engine: ACK
    Engine-->>EventLoop: Shutdown complete

    EventLoop->>MQTT: stop()
    MQTT->>MQTT: loop_stop()
    MQTT->>MQTT: disconnect()

    EventLoop->>EventLoop: Cancel all pending tasks
    EventLoop->>EventLoop: loop.stop()