# ============================================================================
# Factory Eyes: Dockerfile template for an ML service (vision, condition monitoring)
# DRAFT until A1 and A2 confirm their libraries and versions.
# Copy to services/<your-service>/Dockerfile and change the lines marked CHANGE.
#
# Rules for ML images:
# - CPU builds by default: the rig has no GPU (LLD §2). A GPU base comes only
#   if a GPU machine is used for the edge-latency tests (W11-W12).
# - Model weights are NOT copied into the image and NOT in Git. They are mounted
#   from a volume or downloaded from object storage / the model registry at start
#   (MODEL_DIR below). The image stays small and a new model needs no rebuild.
# ============================================================================
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MODEL_DIR=/models

# libgomp1: OpenMP runtime used by many ML libraries (PyTorch, scikit-learn, LightGBM).
# Use opencv-python-HEADLESS in requirements.txt, so no GUI libraries are needed.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# requirements.txt should start with this line, so pip installs the small
# CPU-only PyTorch wheels instead of the multi-GB CUDA ones:
#   --extra-index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# CHANGE: your package folder
COPY app ./app

RUN useradd --create-home appuser && mkdir -p /models && chown appuser /models
USER appuser

EXPOSE 8000
# Models can take a while to load: longer start period.
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

# CHANGE: your module (an API with uvicorn, or a worker with python -m ...)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
