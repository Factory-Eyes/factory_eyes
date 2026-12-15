# Dockerfile templates

Owner: Sama Sameh (D). Copy the template that fits your service, change the lines
marked `CHANGE`, and tag Sama as reviewer on the PR that adds it to `docker-compose.yml`.

## Which template is for me?

| Your service | Template | Examples |
|---|---|---|
| Python service **with an HTTP API** (FastAPI) | `python-service.Dockerfile` | auth, api, kpi, decision, twin, assistant |
| Python **background worker** (a Kafka loop, no API) | `python-worker.Dockerfile` + `worker_health.py` | Kafka-to-database writers, alignment, simulator |
| **ML** service (PyTorch, ONNX Runtime, scikit-learn...) | `ml-service.Dockerfile` (draft until A1/A2 confirm libraries) | vision, condition |
| **Frontend** (React + Vite) | `frontend.Dockerfile` + `frontend-nginx.conf` | frontend |
| **One-time job** (e.g. database migrations) | `python-service.Dockerfile` with a different `CMD`, no `HEALTHCHECK` | migrations, seed data |
| Needs files from **outside its folder** (e.g. `contracts/schemas`) | Any of the above, built from the **repo root** (see below) | streaming (gateway) |

## How to use

```bash
cp infra/templates/<template> services/<your-service>/Dockerfile
# change the CHANGE lines, pin package versions in requirements.txt, then:
docker build -t fe-<your-service> services/<your-service>
docker run --rm fe-<your-service>
```

## Rules (checked in review)

- Runs as a **non-root** user.
- Answers **`GET /health`** with 200 (workers: through `worker_health.py`). The compose healthcheck and `depends_on` rely on it.
- **No secrets** in the Dockerfile or the image: read them from environment variables, set in `.env`.
- An **empty** environment variable counts as "not set" (compose passes missing `.env` values as `""`): use `os.environ.get("X") or default`.
- **Pinned versions**: exact base image tags and exact package versions.
- On the **`backend`** network. **No `ports:`** except the API and the frontend.
- AI services under `profiles: ["ai"]`, the frontend under `profiles: ["ui"]`.
- **No data or model weights in the image or in Git.**

## Background workers

A worker has no web API, so without help Docker cannot tell whether it is alive.
Copy `worker_health.py` into your package:

```python
from .worker_health import start_health_server, heartbeat

def main():
    start_health_server()            # once, at startup (port 8000)
    while True:
        msg = consumer.poll(1.0)
        heartbeat()                  # every loop, even without a message
        if msg is None:
            continue
        ...
```

`GET /health` answers 200 while the loop runs, and 503 if it has not called
`heartbeat()` for 60 s (a stuck worker is reported as unhealthy).

## ML services (draft)

- **CPU by default** (the rig has no GPU). Start `requirements.txt` with
  `--extra-index-url https://download.pytorch.org/whl/cpu` so pip installs the small CPU PyTorch.
- Use `opencv-python-headless`, not `opencv-python`.
- **Model weights are not in the image**: mount them or download them at start into `MODEL_DIR` (`/models`), from object storage or the model registry (W8).
- Tests in CI must not need real weights or datasets: use tiny fake inputs.
- To confirm with A1 and A2: exact libraries and versions, model sizes, and whether an API or a worker.

## Frontend

- Two stages: Node builds the site, nginx (running as a normal user, port **8080**) serves it.
- Copy `frontend-nginx.conf` to `frontend/nginx.conf`. It sends `/api/...` to the `api` container, so the browser uses one address (no CORS) and only the frontend needs a published port.
- Pin the `node` and `nginx-unprivileged` tags to the newest exact versions.

## Compose entry examples

```yaml
  # API service
  my-service:
    build: ./services/my-service
    restart: unless-stopped
    environment:
      SOME_SETTING: ${SOME_SETTING}
    networks: [backend]

  # Worker
  my-worker:
    build: ./services/my-worker
    restart: unless-stopped
    depends_on:
      kafka-init:
        condition: service_completed_successfully
    networks: [backend]

  # ML service
  vision:
    build: ./services/vision
    profiles: ["ai"]
    volumes:
      - ./models/vision:/models:ro      # or download at start
    networks: [backend]

  # Frontend
  frontend:
    build: ./frontend
    profiles: ["ui"]
    depends_on: [api]
    ports: ["8080:8080"]
    networks: [frontend]

  # One-time job
  db-migrate:
    build: ./services/database
    command: ["alembic", "upgrade", "head"]
    restart: "no"
    networks: [backend]
```

If your service needs files outside its folder, build from the repo root:
```yaml
    build:
      context: .
      dockerfile: services/my-service/Dockerfile
```
and write the `COPY` lines with full paths from the repo root (see `services/streaming/Dockerfile`).
