# Troubleshooting

This guide covers common issues and their solutions when working with the UNS Telemetry Simulator.

---

## Table of Contents

1. [Installation Issues](#installation-issues)
2. [MQTT Connection Problems](#mqtt-connection-problems)
3. [Simulator Issues](#simulator-issues)
4. [API Issues](#api-issues)
5. [Performance Issues](#performance-issues)
6. [Docker Issues](#docker-issues)
7. [Configuration Issues](#configuration-issues)

---

## Installation Issues

### Issue: `ModuleNotFoundError: No module named 'dotenv'`

**Symptom:**
```
ModuleNotFoundError: No module named 'dotenv'
```

**Cause:** `python-dotenv` is not installed.

**Fix:**
```bash
pip install python-dotenv
```

Or install all dependencies:
```bash
pip install -r requirements.txt
```

---

### Issue: `ModuleNotFoundError: No module named 'paho.mqtt'`

**Symptom:**
```
ModuleNotFoundError: No module named 'paho.mqtt'
```

**Cause:** `paho-mqtt` is not installed.

**Fix:**
```bash
pip install paho-mqtt>=2.0.0
```

---

### Issue: Python version too old

**Symptom:**
```
SyntaxError: invalid syntax
```

**Cause:** Python 3.11+ is required.

**Fix:**
```bash
# Check Python version
python3 --version

# Install Python 3.11+
# Ubuntu/Debian
sudo apt install python3.11

# macOS
brew install python@3.11

# Windows
# Download from python.org
```

---

## MQTT Connection Problems

### Issue: MQTT connection timeout

**Symptom:**
```
2026-07-24T14:59:42 [WARNING] src.publishers.mqtt_client: Timed out waiting for MQTT connection
2026-07-24T14:59:42 [WARNING] __main__: MQTT connection attempt 1/15 failed. Retrying in 2s...
```

**Cause:** MQTT broker is not reachable.

**Fix:**
1. Verify broker is running:
   ```bash
   # Test connection
   mosquitto_sub -h localhost -t "test" -v
   ```

2. Check `MQTT_HOST` and `MQTT_PORT` in `.env`:
   ```bash
   MQTT_HOST=localhost
   MQTT_PORT=1883
   ```

3. Check firewall rules:
   ```bash
   # Allow port 1883
   sudo ufw allow 1883/tcp
   ```

4. Test with public broker:
   ```bash
   MQTT_HOST=test.mosquitto.org python -m src.main
   ```

---

### Issue: MQTT authentication failure

**Symptom:**
```
2026-07-24T14:59:42 [ERROR] src.publishers.mqtt_client: Failed to connect to MQTT broker: rc=4
```

**Cause:** Invalid username/password.

**Fix:**
1. Verify credentials in `.env`:
   ```bash
   MQTT_USER=your_username
   MQTT_PASSWORD=your_password
   ```

2. Test credentials with mosquitto client:
   ```bash
   mosquitto_sub -h localhost -u your_username -P your_password -t "test" -v
   ```

3. Check broker authentication settings

---

### Issue: Messages not being published

**Symptom:**
```
2026-07-24T14:59:42 [WARNING] src.publishers.mqtt_client: MQTT not connected, dropping message to ...
```

**Cause:** MQTT client thinks it's not connected.

**Fix:**
1. Check broker logs for connection issues
2. Verify network stability
3. Increase keepalive:
   ```bash
   MQTT_KEEPALIVE=120
   ```

4. Check for firewall blocking outbound connections

---

### Issue: Connection drops frequently

**Symptom:**
```
2026-07-24T14:59:42 [WARNING] src.publishers.mqtt_client: Disconnected from MQTT broker
2026-07-24T14:59:42 [INFO] src.publishers.mqtt_client: Connected to MQTT broker
```

**Cause:** Network instability or broker overload.

**Fix:**
1. Increase keepalive:
   ```bash
   MQTT_KEEPALIVE=120
   ```

2. Check network stability (ping broker)
3. Verify broker capacity (check EMQX/Mosquitto logs)
4. Reduce publish rate (increase `publish_interval_ms`)

---

## Simulator Issues

### Issue: Assets not starting

**Symptom:**
```
2026-07-24T14:59:42 [INFO] src.engine.state_machine: Asset PUMP-101 state transition: STOPPED -> STARTING
# No further transitions
```

**Cause:** State machine not transitioning to RUNNING.

**Fix:**
1. Check `START_DELAY_SECONDS` in `.env`:
   ```bash
   START_DELAY_SECONDS=3.0
   ```

2. Wait for auto-start delay (3 seconds by default)

3. Check for errors in state machine logs

4. Manually trigger transition via API:
   ```bash
   curl -X POST http://localhost:8000/api/v1/assets/PUMP-101/state \
     -H "Content-Type: application/json" \
     -d '{"target_state": "STARTING", "trigger": "manual"}'
   ```

---

### Issue: No telemetry being published

**Symptom:**
```
# No edge telemetry messages in MQTT
```

**Cause:** Assets not in RUNNING state or physics engine not stepping.

**Fix:**
1. Check asset state:
   ```bash
   curl http://localhost:8000/api/v1/assets
   ```

2. Verify assets are RUNNING:
   ```json
   {
     "PUMP-101": {
       "state": {
         "current_state": "RUNNING"
       }
     }
   }
   ```

3. Check physics engine logs for errors

4. Verify `publish_interval_ms` is set in topology

---

### Issue: Ctrl+C doesn't work during startup

**Symptom:**
```
# Pressing Ctrl+C does nothing during MQTT retry loop
```

**Cause:** Signal handlers not registered or `python-dotenv` not installed.

**Fix:**
1. Install `python-dotenv`:
   ```bash
   pip install python-dotenv
   ```

2. Verify signal handlers are registered (check logs for "Registered signal handlers")

3. On Windows, signal handlers may not work — use Ctrl+Break instead

---

### Issue: High CPU usage

**Symptom:**
```
# CPU usage > 50% for 22 assets
```

**Cause:** Too many assets or too frequent publishing.

**Fix:**
1. Increase `publish_interval_ms` in topology:
   ```yaml
   publish_interval_ms: 2000  # Instead of 1000
   ```

2. Reduce number of assets

3. Check for infinite loops in custom code

4. Profile with:
   ```bash
   pip install py-spy
   py-spy top --pid $(pgrep -f src.main)
   ```

---

## API Issues

### Issue: API not responding

**Symptom:**
```
curl: (7) Failed to connect to localhost port 8000: Connection refused
```

**Cause:** API server not started or wrong port.

**Fix:**
1. Check `API_PORT` in `.env`:
   ```bash
   API_PORT=8000
   ```

2. Verify uvicorn is running (check logs for "Started server process")

3. Check firewall rules:
   ```bash
   sudo ufw allow 8000/tcp
   ```

4. Test with different port:
   ```bash
   API_PORT=8001 python -m src.main
   ```

---

### Issue: 404 on valid asset_id

**Symptom:**
```json
{
  "detail": "Asset PUMP-101 not found"
}
```

**Cause:** Asset not initialized or wrong asset_id.

**Fix:**
1. Verify asset exists in topology:
   ```bash
   grep "PUMP-101" config/plant_topology.yaml
   ```

2. Check asset was initialized (logs show "Initialized asset PUMP-101")

3. List all assets:
   ```bash
   curl http://localhost:8000/api/v1/assets | jq 'keys'
   ```

4. Restart simulator

---

### Issue: 409 on state transition

**Symptom:**
```json
{
  "detail": "Invalid transition to RUNNING from current state STOPPED"
}
```

**Cause:** Invalid state transition (must go through STARTING).

**Fix:**
1. Check valid transitions in state machine docs

2. Transition to STARTING first:
   ```bash
   curl -X POST http://localhost:8000/api/v1/assets/PUMP-101/state \
     -H "Content-Type: application/json" \
     -d '{"target_state": "STARTING", "trigger": "manual"}'
   ```

3. Wait 3 seconds for auto-start

---

### Issue: CORS errors in browser

**Symptom:**
```
Access to fetch at 'http://localhost:8000/api/v1/assets' from origin 'http://localhost:3000' has been blocked by CORS policy
```

**Cause:** CORS not enabled in FastAPI.

**Fix:**
1. Add CORS middleware to `src/api/server.py`:
   ```python
   from fastapi.middleware.cors import CORSMiddleware

   app.add_middleware(
       CORSMiddleware,
       allow_origins=["http://localhost:3000"],
       allow_credentials=True,
       allow_methods=["*"],
       allow_headers=["*"],
   )
   ```

2. For production, specify exact origins:
   ```python
   allow_origins=["https://your-frontend.com"]
   ```

---

## Performance Issues

### Issue: Slow physics engine

**Symptom:**
```
# Physics tick takes > 1 second
```

**Cause:** Too many assets or complex physics calculations.

**Fix:**
1. Reduce number of assets

2. Increase tick interval:
   ```bash
   SIM_TICK_INTERVAL=2.0
   ```

3. Profile physics engine:
   ```python
   import time
   start = time.time()
   physics.step(dt=1.0)
   print(f"Tick duration: {time.time() - start:.3f}s")
   ```

---

### Issue: Memory leak

**Symptom:**
```
# Memory usage grows continuously
```

**Cause:** Tasks not being cleaned up or circular references.

**Fix:**
1. Monitor memory:
   ```bash
   watch -n 1 ps aux | grep src.main
   ```

2. Check for unclosed tasks:
   ```python
   import asyncio
   tasks = asyncio.all_tasks()
   print(f"Active tasks: {len(tasks)}")
   ```

3. Restart simulator periodically

4. Profile with:
   ```bash
   pip install memory_profiler
   python -m memory_profiler src/main.py
   ```

---

### Issue: MQTT publish queue backing up

**Symptom:**
```
# Messages delayed or dropped
```

**Cause:** Broker overloaded or network slow.

**Fix:**
1. Check broker capacity:
   ```bash
   # EMQX dashboard
   open http://localhost:18083
   ```

2. Reduce publish rate:
   ```yaml
   publish_interval_ms: 2000  # Instead of 1000
   ```

3. Use QoS 0 instead of QoS 1:
   ```bash
   MQTT_QOS=0
   ```

4. Add publish queue monitoring

---

## Docker Issues

### Issue: Container won't start

**Symptom:**
```
docker: Error response from daemon: ...
```

**Cause:** Missing dependencies or configuration errors.

**Fix:**
1. Check logs:
   ```bash
   docker logs uns-simulator
   ```

2. Verify environment variables:
   ```bash
   docker exec uns-simulator env | grep MQTT
   ```

3. Test image locally:
   ```bash
   docker run -it uns-simulator:latest python -c "import sys; print(sys.version)"
   ```

4. Rebuild image:
   ```bash
   docker build --no-cache -t uns-simulator:latest .
   ```

---

### Issue: MQTT connection refused in Docker

**Symptom:**
```
2026-07-24T14:59:42 [WARNING] src.publishers.mqtt_client: Timed out waiting for MQTT connection
```

**Cause:** Wrong MQTT_HOST or network issues.

**Fix:**
1. Use service name as host:
   ```yaml
   environment:
     - MQTT_HOST=emqx  # Not localhost
   ```

2. Verify network:
   ```bash
   docker exec uns-simulator ping emqx
   ```

3. Check `depends_on` in docker-compose.yml:
   ```yaml
   depends_on:
     emqx:
       condition: service_healthy
   ```

---

### Issue: Volume mount not working

**Symptom:**
```
# Changes to config/ not reflected in container
```

**Cause:** Wrong volume mount path.

**Fix:**
1. Check docker-compose.yml:
   ```yaml
   volumes:
     - ./config:/app/config  # Correct
     - ./config:/config      # Wrong
   ```

2. Verify working directory in Dockerfile:
   ```dockerfile
   WORKDIR /app
   ```

3. Restart container:
   ```bash
   docker compose down
   docker compose up -d
   ```

---

## Configuration Issues

### Issue: YAML parse error

**Symptom:**
```
yaml.scanner.ScannerError: while scanning for the next token
```

**Cause:** Invalid YAML syntax.

**Fix:**
1. Validate YAML:
   ```bash
   python3 -c "import yaml; yaml.safe_load(open('config/plant_topology.yaml'))"
   ```

2. Check for:
   - Tabs instead of spaces
   - Missing colons
   - Incorrect indentation
   - Special characters without quotes

3. Use YAML linter:
   ```bash
   pip install yamllint
   yamllint config/
   ```

---

### Issue: Schema validation errors

**Symptom:**
```
2026-07-24T14:59:42 [WARNING] src.formatters.validator: Edge payload validation failed: ...
```

**Cause:** Payload doesn't match schema.

**Fix:**
1. Check error message for field path:
   ```
   $.metadata.asset_id: 'asset_id' is a required property
   ```

2. Compare payload against schema in `schemas/edge.json`

3. Add missing fields to payload

4. Check for typos in field names

---

### Issue: Profile not found

**Symptom:**
```
2026-07-24T14:59:42 [WARNING] Profile 'my_profile' not found for asset MY-ASSET-001
```

**Cause:** Profile name mismatch.

**Fix:**
1. Check profile name in `plant_topology.yaml`:
   ```yaml
   profile: my_profile  # Must match exactly
   ```

2. Verify profile exists in `physics_profiles.yaml`:
   ```yaml
   profiles:
     my_profile:  # Must match exactly (case-sensitive)
       ...
   ```

3. Check for typos or extra whitespace

---

### Issue: .env file not loading

**Symptom:**
```
# Environment variables not being read from .env
```

**Cause:** `python-dotenv` not installed or `.env` in wrong location.

**Fix:**
1. Install `python-dotenv`:
   ```bash
   pip install python-dotenv
   ```

2. Verify `.env` is in project root:
   ```
   unified-namespace-schemas/
   ├── .env
   ├── src/
   ├── config/
   └── ...
   ```

3. Check `.env` format (no spaces around `=`):
   ```bash
   MQTT_HOST=localhost  # Correct
   MQTT_HOST = localhost  # Wrong
   ```

4. Verify `.env` is in `.gitignore`:
   ```bash
   echo ".env" >> .gitignore
   ```

---

## General Troubleshooting

### Enable Debug Logging

```bash
# In .env
LOG_LEVEL=DEBUG
```

This will show detailed diagnostic information.

---

### Check System Resources

```bash
# CPU and memory
top

# Disk space
df -h

# Network connections
netstat -tulpn | grep 1883
```

---

### Verify MQTT Messages

```bash
# Subscribe to all topics
mosquitto_sub -h localhost -t "#" -v

# Subscribe to specific asset
mosquitto_sub -h localhost -t "ABC/Plant-01/+/+/+/PUMP-101/#" -v

# Subscribe with wildcard
mosquitto_sub -h localhost -t "ABC/+/+/+/+/+/edge/#" -v
```

### Test API Endpoints

```bash
# Health check
curl http://localhost:8000/health

# List assets
curl http://localhost:8000/api/v1/assets | jq

# Force state transition
curl -X POST http://localhost:8000/api/v1/assets/PUMP-101/state \
  -H "Content-Type: application/json" \
  -d '{"target_state": "STARTING", "trigger": "manual"}'

# Inject fault
curl -X POST http://localhost:8000/api/v1/assets/FILLER-01/inject-fault \
  -H "Content-Type: application/json" \
  -d '{"fault_type": "overheat", "fault_code": "TEST_001"}'
```

---

### Get Help

- **GitHub Issues:** https://github.com/nimish-nirmal/unified-namespace-schemas/issues
- **Documentation:** See `docs/` directory
- **Logs:** Check application logs with `LOG_LEVEL=DEBUG`

---

## Common Error Messages

| Error | Cause | Fix |
|-------|-------|-----|
| `Timed out waiting for MQTT connection` | Broker unreachable | Check `MQTT_HOST`, verify broker running |
| `Schema validation failed` | Payload doesn't match schema | Check error message, compare against schema |
| `Profile not found` | Profile name mismatch | Check `plant_topology.yaml` vs `physics_profiles.yaml` |
| `Asset not found` | Invalid asset_id | Verify asset exists in topology |
| `Invalid transition` | Wrong state transition | Check valid transitions in state machine docs |
| `ModuleNotFoundError` | Missing dependency | Run `pip install -r requirements.txt` |
| `YAML parse error` | Invalid YAML syntax | Validate with `python3 -c "import yaml; yaml.safe_load(...)"` |