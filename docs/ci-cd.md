# CI/CD Pipeline

This document describes the continuous integration and deployment pipeline for the UNS Telemetry Simulator.

---

## Overview

The CI/CD pipeline automates testing, building, and deployment of the simulator using GitHub Actions.

**Workflow file:** `.github/workflows/ci.yml`

---

## Pipeline Stages

```mermaid
flowchart LR
    Commit[Commit/Push PR] --> Lint[Lint<br/>flake8]
    Lint --> Type[Type Check<br/>mypy]
    Type --> Security[Security Scan<br/>bandit]
    Security --> Test[Test<br/>pytest]
    Test --> Build[Build<br/>Docker]
    Build --> DeployStaging[Deploy Staging]
    DeployStaging --> DeployProd[Deploy Production]
```

---

## GitHub Actions Workflow

### Workflow File

**`.github/workflows/ci.yml`:**

```yaml
name: CI/CD Pipeline

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install flake8
      - run: flake8 src/ --max-line-length=100 --exclude=__pycache__

  type-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install mypy
      - run: mypy src/ --ignore-missing-imports

  security:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install bandit
      - run: bandit -r src/ -f json -o bandit-report.json || true

  test:
    runs-on: ubuntu-latest
    services:
      mosquitto:
        image: eclipse-mosquitto:2
        ports:
          - 1883:1883
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: pip install pytest pytest-asyncio pytest-cov
      - run: pytest tests/ -v --cov=src --cov-report=xml

  build:
    needs: [lint, type-check, security, test]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/build-push-action@v5
        with:
          context: .
          push: false
          tags: uns-simulator:${{ github.sha }}

  deploy-staging:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/develop'
    steps:
      - uses: actions/checkout@v4
      - run: echo "Deploying to staging..."
      # Add staging deployment steps here

  deploy-prod:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v4
      - run: echo "Deploying to production..."
      # Add production deployment steps here
```

---

## Stage Details

### 1. Lint

**Tool:** flake8

**Purpose:** Enforce code style and catch syntax errors

**Configuration:**
```ini
# .flake8
[flake8]
max-line-length = 100
exclude = __pycache__, .venv, venv
ignore = E501, W503
```

**Run locally:**
```bash
pip install flake8
flake8 src/ --max-line-length=100
```

---

### 2. Type Check

**Tool:** mypy

**Purpose:** Static type checking

**Configuration:**
```ini
# mypy.ini
[mypy]
python_version = 3.12
warn_return_any = True
warn_unused_configs = True
ignore_missing_imports = True
```

**Run locally:**
```bash
pip install mypy
mypy src/ --ignore-missing-imports
```

---

### 3. Security Scan

**Tool:** bandit

**Purpose:** Find common security vulnerabilities

**Run locally:**
```bash
pip install bandit
bandit -r src/ -f json -o bandit-report.json
```

**Common issues detected:**
- Hardcoded passwords
- SQL injection vulnerabilities
- Insecure deserialization
- Command injection

---

### 4. Test

**Tool:** pytest

**Purpose:** Run unit and integration tests

**Test structure:**

```mermaid
graph BT
    TESTS[tests/]
    INIT[__init__.py]
    CONFTEST[conftest.py]
    TOPO[test_topology.py]
    PHYS[test_physics.py]
    SM[test_state_machine.py]
    VAL[test_validator.py]
    MQTT[test_mqtt.py]
    API[test_api.py]
    
    TESTS --> INIT
    TESTS --> CONFTEST
    TESTS --> TOPO
    TESTS --> PHYS
    TESTS --> SM
    TESTS --> VAL
    TESTS --> MQTT
    TESTS --> API
```

**Run locally:**
```bash
pip install pytest pytest-asyncio pytest-cov
pytest tests/ -v --cov=src --cov-report=html
```

**Coverage target:** 80%+

---

### 5. Build

**Tool:** Docker Buildx

**Purpose:** Build Docker image

**Run locally:**
```bash
docker build -t uns-simulator:latest .
```

**Image layers:**

```mermaid
graph BT
    L1[Layer 1: Python 3.12-slim<br/>base image]
    L2[Layer 2: System dependencies<br/>gcc]
    L3[Layer 3: Python dependencies<br/>requirements.txt]
    L4[Layer 4: Application code<br/>src/, config/, schemas/]
    
    L1 --> L2
    L2 --> L3
    L3 --> L4
```

---

### 6. Deploy

**Targets:**
- **Staging:** `develop` branch → staging environment
- **Production:** `main` branch → production environment

**Deployment methods:**
- Docker Compose
- Kubernetes
- Systemd service

---

## Branching Strategy

```mermaid
graph BT
    MAIN[main<br/>production]
    DEVELOP[develop<br/>staging]
    FEATURE[feature/*<br/>development]
    BUGFIX[bugfix/*<br/>hotfixes]
    RELEASE[release/*<br/>release preparation]
    
    MAIN --> DEVELOP
    DEVELOP --> FEATURE
    DEVELOP --> BUGFIX
    DEVELOP --> RELEASE
```

**Workflow:**
1. Create feature branch from `develop`
2. Develop and test locally
3. Push branch and open PR to `develop`
4. CI runs tests on PR
5. Merge to `develop` → auto-deploy to staging
6. Test in staging
7. Merge `develop` to `main` → auto-deploy to production

---

## Environment Variables

### GitHub Secrets

Store sensitive values in GitHub Secrets:

```bash
# Settings → Secrets and variables → Actions

# MQTT
MQTT_HOST=emqx.production.com
MQTT_PORT=1883
MQTT_USER=simulator
MQTT_PASSWORD=secret

# API
API_HOST=0.0.0.0
API_PORT=8000

# Docker
DOCKER_REGISTRY=ghcr.io
DOCKER_USERNAME=github-actions
DOCKER_PASSWORD=ghp_...

# Deployment
SSH_HOST=production-server.com
SSH_USER=deploy
SSH_KEY=-----BEGIN RSA PRIVATE KEY-----
...
```

---

## Local Development Workflow

### 1. Pre-commit Hooks

Install pre-commit hooks to run checks before each commit:

```bash
pip install pre-commit
pre-commit install
```

**`.pre-commit-config.yaml`:**
```yaml
repos:
  - repo: https://github.com/pycqa/flake8
    rev: 7.0.0
    hooks:
      - id: flake8

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.8.0
    hooks:
      - id: mypy

  - repo: https://github.com/PyCQA/bandit
    rev: 1.7.5
    hooks:
      - id: bandit
```

---

### 2. Run Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html

# Run specific test
pytest tests/test_physics.py::test_thermal_dynamics -v
```

---

### 3. Build Docker Image

```bash
# Build
docker build -t uns-simulator:latest .

# Test
docker run -d -p 8000:8000 --name uns-simulator uns-simulator:latest
curl http://localhost:8000/health
docker stop uns-simulator
docker rm uns-simulator
```

---

## Monitoring CI/CD

### GitHub Actions Dashboard

View pipeline status:
- **Repository:** `Actions` tab
- **Workflow runs:** List of all CI/CD runs
- **Job status:** Pass/fail for each stage
- **Logs:** Detailed logs for debugging

### Notifications

Configure notifications for pipeline failures:

```yaml
# In workflow file
- name: Notify on failure
  if: failure()
  run: |
    curl -X POST https://hooks.slack.com/services/... \
      -H 'Content-Type: application/json' \
      -d '{"text": "CI/CD pipeline failed for ${{ github.repository }}"}'
```

---

## Deployment Strategies

### Blue-Green Deployment

```mermaid
graph LR
    LB[Load Balancer]
    PROD[Production Blue]
    STAGE[Staging Green]
    
    PROD --> LB
    STAGE --> LB
```

**Steps:**
1. Deploy new version to Green
2. Test Green environment
3. Switch load balancer to Green
4. Keep Blue as rollback option

---

### Rolling Update

```yaml
# Kubernetes
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
```

**Behavior:**
- Deploy new pod
- Wait for health check
- Terminate old pod
- Repeat until all pods updated

---

## Rollback

### Docker Compose

```bash
# Rollback to previous version
docker compose down
docker compose up -d --force-recreate --no-deps uns-simulator:previous-version
```

### Kubernetes

```bash
# Rollback deployment
kubectl rollout undo deployment/uns-simulator

# Check rollout status
kubectl rollout status deployment/uns-simulator
```

---

## Best Practices

1. **Run CI on every PR** — Catch issues before merge
2. **Block merge on test failures** — Use branch protection rules
3. **Use semantic versioning** — Tag releases with `v1.2.3`
4. **Automate deployments** — Reduce human error
5. **Monitor production** — Set up alerts for failures
6. **Keep secrets secure** — Use GitHub Secrets, never commit credentials
7. **Test in staging first** — Validate before production deploy
8. **Document changes** — Update CHANGELOG.md with each release

---

## Troubleshooting

**Issue:** Tests fail in CI but pass locally  
**Fix:** Check environment differences (Python version, dependencies, MQTT broker)

**Issue:** Docker build fails  
**Fix:** Check Dockerfile syntax, verify base image exists, check network connectivity

**Issue:** Deployment fails  
**Fix:** Check SSH credentials, verify server resources, check application logs

**Issue:** Flake8 reports style errors  
**Fix:** Run `flake8 src/` locally and fix issues before pushing

**Issue:** Mypy reports type errors  
**Fix:** Add type hints or `# type: ignore` comments for third-party libraries