# Main Application

**File:** `src/main.py`

Application entry point that coordinates all subsystems: physics engine, state machine, MQTT publishing, and REST API.

---

## Overview

```python
python -m src.main
```

Or programmatically:

```python
import asyncio
from src.main import main

asyncio.run(main())
```

---

## Startup Sequence

```mermaid
flowchart TD
    Start[Start Application] --> LoadConfig[Load Configuration]
    LoadConfig --> InitSubs[Initialize Subsystems]
    InitSubs --> WaitMQTT[Wait for MQTT Connection]
    WaitMQTT --> StartServices[Start Services]
    StartServices --> RunLoop[Run Main Loop]
    RunLoop --> Shutdown[Shutdown]
    
    LoadConfig -->|1| Topo[plant_topology.yaml<br/>22 assets]
    LoadConfig -->|2| Phys[physics_profiles.yaml<br/>16 profiles]
    LoadConfig -->|3| Env[.env file]
    
    InitSubs -->|4| Validator[SchemaValidator<br/>4 schemas]
    InitSubs -->|5| MQTT[MqttPublisher<br/>connect to broker]
    InitSubs -->|6| Engine[SimulatorEngine<br/>22 state machines]
    
    WaitMQTT -->|7| Retry[Retry 15 times<br/>2s interval]
    WaitMQTT -->|8| Verify[Verify stability]
    WaitMQTT -->|9| Test[Proof-of-life test]
    WaitMQTT -->|10| Exit[Exit if unreachable]
    
    StartServices -->|11| Birth[Publish birth certificates<br/>retained]
    StartServices -->|12| AutoStart[Auto-start assets<br/>STOPPED → STARTING → RUNNING]
    StartServices -->|13| API[Start FastAPI server<br/>port 8000]
    StartServices -->|14| Tick[Enter main tick loop<br/>1Hz]
    
    RunLoop -->|15| Physics[Physics tick<br/>1s interval]
    RunLoop -->|16| Edge[Publish edge telemetry]
    RunLoop -->|17| Threshold[Check thresholds]
    RunLoop -->|18| State[Handle state transitions]
```

---

## Key Functions

### `main()`

Application entry point (async).

```python
async def main():
    # 1. Load topology
    topology = load_topology()
    
    # 2. Load physics profiles
    physics_profiles = load_physics_profiles()
    
    # 3. Initialize validator
    validator = SchemaValidator()
    
    # 4. Connect to MQTT
    mqtt = MqttPublisher()
    mqtt.start()
    connected = await wait_for_mqtt(mqtt, shutdown_event)
    
    # 5. Create engine
    engine = SimulatorEngine(topology, physics_profiles, validator, mqtt)
    engine.initialize_assets()
    
    # 6. Start API server
    app = create_app(asset_registry=engine.assets, simulator_engine=engine)
    
    # 7. Run concurrently
    await asyncio.gather(engine_task, api_task, wait_for_shutdown())
```

---

### `wait_for_mqtt(mqtt, shutdown_event, max_retries=15) -> bool`

Retry MQTT connection with shutdown awareness.

```python
connected = await wait_for_mqtt(mqtt, shutdown_event)
if not connected:
    sys.exit(1)
```

**Behavior:**
- Retries up to 15 times (30 seconds total)
- Checks `shutdown_event` between retries
- Returns `False` if shutdown requested or all retries exhausted

---

### `wait_for_shutdown()`

Wait for shutdown signal and gracefully stop all services.

```python
async def wait_for_shutdown():
    await shutdown_event.wait()
    
    # 1. Stop engine
    await engine.shutdown()
    
    # 2. Stop MQTT
    mqtt.stop()
    
    # 3. Stop API server
    uvicorn_server.should_exit = True
    
    # 4. Wait for tasks to finish
    await asyncio.gather(engine_task, api_task, timeout=5.0)
```

---

## SimulatorEngine Class

Coordinates all simulation subsystems.

### Key Methods

#### `initialize_assets()`

Create state machines and physics instances for all assets.

```python
engine.initialize_assets()
# Creates 22 state machines + 22 physics instances
```

---

#### `run()`

Main simulation loop.

```python
async def run(self):
    # Publish birth certificates
    await self.publish_all_birth_certificates()
    
    # Auto-start all assets
    for asset_id, registry in self.assets.items():
        await sm.transition_to(AssetState.STARTING, trigger="auto_start")
    
    # Main tick loop
    while not self._shutdown.is_set():
        await self._tick_cycle()
        await asyncio.sleep(self.tick_interval)
```

---

#### `_tick_cycle()`

Execute one simulation tick for all running assets.

```python
async def _tick_cycle(self):
    for asset_id, registry in self.assets.items():
        if registry["state_machine"].state == AssetState.RUNNING:
            await self._publish_edge_telemetry(asset_id)
```

---

#### `shutdown()`

Gracefully shut down the engine.

```python
async def shutdown(self):
    self._shutdown.set()
    
    # Stop all assets
    for asset_id, registry in self.assets.items():
        sm = registry["state_machine"]
        if sm.state in (AssetState.RUNNING, AssetState.STARTING):
            await sm.transition_to(AssetState.STOPPED, trigger="shutdown")
    
    # Wait for publishes to complete
    await asyncio.sleep(0.5)
```

---

## Signal Handling

The application handles `SIGINT` (Ctrl+C) and `SIGTERM` for graceful shutdown:

```python
shutdown_event = asyncio.Event()

async def shutdown_handler():
    shutdown_event.set()

loop.add_signal_handler(signal.SIGINT, lambda: asyncio.create_task(shutdown_handler()))
```

**Shutdown sequence:**
1. Set `shutdown_event`
2. Stop engine tick loop
3. Transition all assets to STOPPED
4. Stop MQTT publisher
5. Stop API server
6. Exit cleanly

---

## Environment Variables

### Loading Order

1. System environment variables
2. `.env` file (if `python-dotenv` is installed)
3. Default values in code

```python
# Load .env file
from dotenv import load_dotenv
load_dotenv()

# Read env vars
mqtt_host = os.environ.get("MQTT_HOST", "localhost")
```

---

## Concurrency Model

The application runs three concurrent tasks:

```python
# Task 1: Simulation engine tick loop
engine_task = asyncio.create_task(engine.run())

# Task 2: FastAPI server
api_task = asyncio.create_task(uvicorn_server.serve())

# Task 3: Shutdown watcher
shutdown_task = asyncio.create_task(wait_for_shutdown())

# Run all three concurrently
await asyncio.gather(engine_task, api_task, shutdown_task)
```

**Task lifecycle:**
- `engine_task`: Runs until `_shutdown` is set
- `api_task`: Runs until `should_exit` is True
- `shutdown_task`: Runs until `shutdown_event` is set

---

## Logging

Logging is configured at startup:

```python
logging.basicConfig(
    level=getattr(logging, log_level, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
```

**Log levels:**
- `DEBUG` — Detailed diagnostic information
- `INFO` — General informational messages (default)
- `WARNING` — Warning messages
- `ERROR` — Error messages

**Example log output:**
```
2026-07-24T14:59:42 [INFO] __main__: UNS Telemetry Simulator v1.0.0
2026-07-24T14:59:42 [INFO] __main__: Loading plant topology...
2026-07-24T14:59:42 [INFO] src.engine.topology: Topology loaded: 22 assets
2026-07-24T14:59:42 [INFO] __main__: Initializing MQTT publisher...
2026-07-24T14:59:42 [INFO] src.publishers.mqtt_client: Connected to MQTT broker
```

---

## Error Handling

### MQTT Connection Failures

```python
mqtt_connected = await wait_for_mqtt(mqtt, shutdown_event)
if not mqtt_connected:
    mqtt.stop()
    logger.error("Cannot start simulator without MQTT broker. Exiting.")
    sys.exit(1)
```

**Behavior:**
- Retries 15 times over 30 seconds
- Exits with error if unreachable
- Responds to Ctrl+C during retries

---

### Unhandled Exceptions

```python
try:
    await asyncio.gather(engine_task, api_task, shutdown_task)
except asyncio.CancelledError:
    pass  # Expected during shutdown
except Exception as exc:
    logger.exception("Fatal error during execution: %s", exc)
finally:
    logger.info("Simulator shutdown complete")
```

---

## Performance

- **Startup time:** ~2 seconds (including MQTT connection)
- **Memory:** ~100MB total
- **CPU:** ~5% per core (22 assets @ 1Hz)

---

## Configuration

### Command-Line Arguments

Currently none — all configuration is via environment variables.

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MQTT_HOST` | `localhost` | MQTT broker host |
| `MQTT_PORT` | `1883` | MQTT broker port |
| `TOPIC_PREFIX` | `Plant` | MQTT topic prefix |
| `API_HOST` | `0.0.0.0` | API bind address |
| `API_PORT` | `8000` | API port |
| `LOG_LEVEL` | `INFO` | Logging level |
| `CONFIG_PATH` | `config/plant_topology.yaml` | Topology YAML path |
| `PROFILES_PATH` | `config/physics_profiles.yaml` | Profiles YAML path |

---

## Troubleshooting

**Issue:** Application won't start  
**Fix:** Check logs for missing dependencies, verify Python 3.11+

**Issue:** MQTT connection timeout  
**Fix:** Verify broker is running, check `MQTT_HOST`/`MQTT_PORT`, ensure network connectivity

**Issue:** Ctrl+C doesn't work  
**Fix:** Ensure `python-dotenv` is installed, signal handlers are registered before MQTT connection

**Issue:** Assets not starting  
**Fix:** Check state machine logs, verify `plant_topology.yaml` syntax

**Issue:** High CPU usage  
**Fix:** Reduce number of assets, increase `publish_interval_ms`, check for infinite loops