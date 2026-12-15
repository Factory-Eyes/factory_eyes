# Edge gateway + simulated clock (one image, two containers; compose picks the command).
# Build context is the REPO ROOT, because the gateway needs contracts/schemas:
#   docker build -f services/streaming/Dockerfile .
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    CONTRACTS_DIR=/app/contracts/schemas \
    GATEWAY_BUFFER_PATH=/data/buffer.db

WORKDIR /app

# 1. Dependencies first: this layer is reused until requirements.txt changes
COPY services/streaming/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2. Then the code and the contracts it validates against
COPY services/streaming/streaming ./streaming
COPY contracts/schemas ./contracts/schemas

# 3. Non-root user; /data holds the gateway's outage buffer (a named volume in compose)
RUN useradd --create-home appuser && mkdir -p /data && chown appuser /data
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

# Default: the gateway. The clock container overrides this with streaming.clock.app:create_app
CMD ["uvicorn", "--factory", "streaming.gateway.app:create_app", "--host", "0.0.0.0", "--port", "8000"]
