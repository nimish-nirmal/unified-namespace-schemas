FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . .

# Create non-root user
RUN useradd -m -u 1000 uns && chown -R uns:uns /app
USER uns

# Default environment variables
ENV MQTT_HOST=localhost \
    MQTT_PORT=1883 \
    API_HOST=0.0.0.0 \
    API_PORT=8000 \
    LOG_LEVEL=INFO

# Expose API port
EXPOSE 8000

# Run the simulator
CMD ["python", "-m", "src.main"]