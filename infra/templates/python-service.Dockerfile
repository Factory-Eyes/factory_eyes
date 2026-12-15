# ============================================================================
# Factory Eyes: Dockerfile template for a Python service (FastAPI or worker)
# Copy to services/<your-service>/Dockerfile and change the lines marked CHANGE.
# Guide: infra/templates/README.md
# ============================================================================

# Python version agreed for the project (ADR / plan: Python 3.11)
FROM python:3.11-slim

# Print logs immediately (docker compose logs) and don't write .pyc files
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# 1. Install dependencies FIRST, so this slow step is cached until requirements change.
#    Pin exact versions in requirements.txt (e.g. fastapi==0.168.0).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2. Copy only the code the service needs (not tests, not .venv, not data).
# CHANGE: your package folder (Dockerfiles do not allow comments at the end of a line)
COPY app ./app

# 3. Never run as root.
RUN useradd --create-home appuser
USER appuser

# 4. Every service listens on 8000 inside its container (compose decides what, if anything, is exposed).
EXPOSE 8000

# 5. Health check: every service must answer GET /health with 200.
#    The slim image has no curl/wget, so Python does the request.
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

# 6. Start command. CHANGE: your module
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
