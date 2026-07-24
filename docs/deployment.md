# Deployment Guide

This guide covers deployment options for the UNS Telemetry Simulator, from local development to production environments.

---

## Table of Contents

1. [Local Development](#local-development)
2. [Docker Deployment](#docker-deployment)
3. [Production Deployment](#production-deployment)
4. [Environment Configuration](#environment-configuration)
5. [Monitoring and Observability](#monitoring-and-observability)

---

## Local Development

### Prerequisites

- Python 3.11+
- pip
- MQTT broker (local or remote)

### Installation

```bash
# Clone repository
git clone https://github.com/nimish-nirmal/unified-namespace-schemas.git
cd unified-namespace-schemas

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install development dependencies (optional)
pip install pytest pytest-asyncio pytest-cov flake8 mypy bandit
```

### Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your settings
nano .env
```

### Running

```bash
# Start the simulator
python -m src.main

# Or with uvicorn directly
uvicorn src.main:main --host 0.0.0.0 --port 8000 --reload
```

### Verifying

```bash
# Check health
curl http://localhost:8000/health

# List assets
curl http://localhost:8000/api/v1/assets

# Subscribe to MQTT topics
mosquitto_sub -h localhost -t "Plant/Plant-01/#" -v
```

---

## Docker Deployment

### Prerequisites

- Docker 20.10+
- Docker Compose 2.0+

### Quick Start

```bash
# Start all services (EMQX + simulator)
cd docker
docker compose up -d

# Check logs
docker compose logs -f uns-simulator

# Stop services
docker compose down
```

### Services

The Docker Compose file defines two services:

#### 1. EMQX MQTT Broker

```mermaid
graph LR
    subgraph "EMQX MQTT Broker"
        MQTT[MQTT Port<br/>1883]
        DASH[Dashboard<br/>18083]
        DATA[Data Volume<br/>emqx-data]
    end
    
    CLIENT[MQTT Client] -->|publish/subscribe| MQTT
    ADMIN[Administrator] -->|web UI| DASH
    MQTT --> DATA
    DASH --> DATA
```

**Access:**
- MQTT: `localhost:1883`
- Dashboard: `http://localhost:18083` (admin/admin)

#### 2. UNS Simulator

```yaml
services:
  uns-simulator:
    build: ..
    ports:
      - "8000:8000"
    environment:
      - MQTT_HOST=emqx
      - MQTT_PORT=1883
      - TOPIC_PREFIX=ABC
      - API_PORT=8000
    depends_on:
      emqx:
        condition: service_healthy
```

**Access:**
- API: `http://localhost:8000`
- Docs: `http://localhost:8000/docs`

### Building the Image

```bash
# Build image
docker build -t uns-simulator:latest ..

# Run manually
docker run -d \
  --name uns-simulator \
  -p 8000:8000 \
  -e MQTT_HOST=emqx \
  -e MQTT_PORT=1883 \
  -e TOPIC_PREFIX=ABC \
  uns-simulator:latest
```

### Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY src/ ./src/
COPY config/ ./config/
COPY schemas/ ./schemas/

# Run
CMD ["python", "-m", "src.main"]
```

---

## Production Deployment

### Systemd Service

Create `/etc/systemd/system/uns-simulator.service`:

```ini
[Unit]
Description=UNS Telemetry Simulator
After=network.target

[Service]
Type=simple
User=uns-user
WorkingDirectory=/opt/uns-simulator
Environment="PATH=/opt/uns-simulator/venv/bin"
EnvironmentFile=/opt/uns-simulator/.env
ExecStart=/opt/uns-simulator/venv/bin/python -m src.main
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Deploy:**
```bash
# Copy files
sudo cp -r . /opt/uns-simulator/
sudo chown -R uns-user:uns-user /opt/uns-simulator

# Install service
sudo systemctl daemon-reload
sudo systemctl enable uns-simulator
sudo systemctl start uns-simulator

# Check status
sudo systemctl status uns-simulator

# View logs
sudo journalctl -u uns-simulator -f
```

### Kubernetes Deployment

**`deployment.yaml`:**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: uns-simulator
spec:
  replicas: 1
  selector:
    matchLabels:
      app: uns-simulator
  template:
    metadata:
      labels:
        app: uns-simulator
    spec:
      containers:
      - name: uns-simulator
        image: uns-simulator:latest
        ports:
        - containerPort: 8000
        env:
        - name: MQTT_HOST
          value: "emqx"
        - name: MQTT_PORT
          value: "1883"
        - name: TOPIC_PREFIX
          value: "ABC"
        - name: API_PORT
          value: "8000"
        resources:
          requests:
            cpu: "500m"
            memory: "256Mi"
          limits:
            cpu: "1000m"
            memory: "512Mi"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
```

**`service.yaml`:**
```yaml
apiVersion: v1
kind: Service
metadata:
  name: uns-simulator
spec:
  selector:
    app: uns-simulator
  ports:
  - port: 8000
    targetPort: 8000
  type: ClusterIP
```

**Deploy:**
```bash
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
kubectl get pods -l app=uns-simulator
```

### Docker Compose (Production)

**`docker-compose.prod.yml`:**
```yaml
services:
  emqx:
    image: emqx:5.5
    ports:
      - "1883:1883"
      - "18083:18083"
    volumes:
      - emqx-data:/opt/emqx/data
      - ./emqx/config:/opt/emqx/config
    restart: always
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:18083/health"]
      interval: 10s
      timeout: 5s
      retries: 5

  uns-simulator:
    build: .
    ports:
      - "8000:8000"
    environment:
      - MQTT_HOST=emqx
      - MQTT_PORT=1883
      - TOPIC_PREFIX=ABC
      - API_PORT=8000
      - LOG_LEVEL=INFO
    volumes:
      - ./config:/app/config
      - ./schemas:/app/schemas
    restart: always
    depends_on:
      emqx:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      timeout: 5s
      retries: 3

volumes:
  emqx-data:
```

**Deploy:**
```bash
docker compose -f docker-compose.prod.yml up -d
```

---

## Environment Configuration

### Production `.env`

```bash
# MQTT
MQTT_HOST=emqx
MQTT_PORT=1883
MQTT_QOS=1
MQTT_CLIENT_ID=uns-simulator-prod
MQTT_KEEPALIVE=60

# API
API_HOST=0.0.0.0
API_PORT=8000

# Logging
LOG_LEVEL=INFO

# Simulation
TOPIC_PREFIX=ABC
```

### Secrets Management

**Option 1: Environment variables**
```bash
export MQTT_PASSWORD=secret
```

**Option 2: Docker secrets**
```bash
echo "secret" | docker secret create mqtt_password -
```

**Option 3: Vault**
```bash
vault write secret/uns-simulator mqtt_password=secret
```

---

## Monitoring and Observability

### Health Checks

```bash
# HTTP health endpoint
curl http://localhost:8000/health

# Response
{
  "status": "healthy",
  "total_assets": 22,
  "running_assets": 22,
  "faulted_assets": 0
}
```

### Logging

**Log format:**
```
2026-07-24T14:59:42 [INFO] __main__: UNS Telemetry Simulator v1.0.0
2026-07-24T14:59:42 [INFO] src.engine.topology: Topology loaded: 22 assets
2026-07-24T14:59:42 [INFO] src.publishers.mqtt_client: Connected to MQTT broker
```

**Log aggregation:**
- Forward logs to ELK stack
- Use Loki + Grafana
- Export to CloudWatch

### Metrics

**Key metrics to monitor:**
- MQTT connection status
- Messages published per second
- Asset state distribution
- Physics engine tick duration
- API request latency

**Example Prometheus metrics (to be implemented):**
```python
from prometheus_client import Counter, Gauge

messages_published = Counter('uns_messages_published_total', 'Total messages published')
assets_running = Gauge('uns_assets_running', 'Number of running assets')
```

### Alerting

**Alert conditions:**
- MQTT connection down > 30s
- API health check failing
- Asset fault rate > 10%
- Physics tick duration > 1s

---

## Scaling

### Horizontal Scaling

Run multiple simulator instances for different plants:

```yaml
# docker-compose.yml
services:
  uns-simulator-plant01:
    environment:
      - TOPIC_PREFIX=ABC/Plant-01
      - API_PORT=8000
    ports:
      - "8000:8000"

  uns-simulator-plant02:
    environment:
      - TOPIC_PREFIX=ABC/Plant-02
      - API_PORT=8001
    ports:
      - "8001:8001"
```

### Vertical Scaling

Increase resources for larger simulations:

```yaml
resources:
  requests:
    cpu: "2000m"
    memory: "1Gi"
  limits:
    cpu: "4000m"
    memory: "2Gi"
```

**Capacity estimates:**
- 22 assets: ~100MB RAM, ~5% CPU
- 100 assets: ~300MB RAM, ~15% CPU
- 500 assets: ~1.5GB RAM, ~50% CPU

---

## Backup and Recovery

### Configuration Backup

```bash
# Backup configs
tar -czf uns-config-backup.tar.gz \
  config/ \
  schemas/ \
  .env \
  docker-compose.yml

# Restore
tar -xzf uns-config-backup.tar.gz
```

### EMQX Data Backup

```bash
# Backup EMQX data
docker exec emqx tar -czf /tmp/emqx-backup.tar.gz /opt/emqx/data
docker cp emqx:/tmp/emqx-backup.tar.gz ./emqx-backup.tar.gz
```

---

## Security

### Network Security

- Use private networks for MQTT
- Enable TLS for MQTT connections
- Restrict API access with firewall rules
- Use VPN for remote access

### Application Security

- Enable authentication on MQTT broker
- Use strong passwords
- Rotate credentials regularly
- Enable audit logging

### Container Security

```dockerfile
# Use non-root user
RUN useradd -m uns-user
USER uns-user

# Scan for vulnerabilities
docker scan uns-simulator:latest
```

---

## Troubleshooting

**Issue:** Container won't start  
**Fix:** Check logs with `docker logs uns-simulator`, verify environment variables

**Issue:** MQTT connection refused  
**Fix:** Ensure EMQX is healthy, check network policies, verify credentials

**Issue:** High memory usage  
**Fix:** Reduce number of assets, increase tick interval, check for memory leaks

**Issue:** Slow API responses  
**Fix:** Increase API resources, add caching, optimize database queries