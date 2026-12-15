# ============================================================================
# Factory Eyes: Dockerfile template for a Python BACKGROUND WORKER
# (a Kafka consumer/producer loop with no web API: e.g. Kafka-to-database
#  writers, time alignment, the scenario simulator).
# Copy to services/<your-service>/Dockerfile and change the lines marked CHANGE.
# Also copy worker_health.py into your package (see infra/templates/README.md).
# ============================================================================
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# CHANGE: your package folder
COPY worker ./worker

RUN useradd --create-home appuser
USER appuser

# The worker starts a tiny health server on 8000 (worker_health.py), so it can
# be checked the same way as every other service.
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=15s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

# CHANGE: your module (the file with the main loop)
CMD ["python", "-m", "worker.main"]
