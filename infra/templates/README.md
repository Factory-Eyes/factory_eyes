# Dockerfile templates

| Template | Use for |
|---|---|
| `python-service.Dockerfile` | Any Python service: FastAPI APIs and background workers (auth, api, kpi, decision, twin, simulator, alignment...) |
| ML template | Coming in W3 for vision and condition monitoring, once A1 and A2 confirm their libraries (PyTorch, ONNX Runtime...) |
| Frontend template | Made with F (Node build, then a small web server) |

## How to use

1. Copy the template into your service folder:
   ```bash
   cp infra/templates/python-service.Dockerfile services/<your-service>/Dockerfile
   ```
2. Change the two lines marked `CHANGE` (your package folder and your start command).
3. Pin every package version in `services/<your-service>/requirements.txt`.
4. Make sure your service answers `GET /health` with HTTP 200.
5. Build and run it locally:
   ```bash
   docker build -t fe-<your-service> services/<your-service>
   docker run --rm fe-<your-service>
   ```
6. Add it to `docker-compose.yml` in your PR (example below) and tag Sama (D) as reviewer.

## Rules (checked in review)

- Runs as a **non-root** user.
- Answers **`GET /health`** (the compose healthcheck depends on it).
- **No secrets** in the Dockerfile or the image: read them from environment variables, set in `.env`.
- Settings come from environment variables; an **empty** variable must count as "not set" (compose passes missing `.env` values as `""`).
- On the **`backend`** network. **No `ports:`** unless it's the API or the frontend.
- Put AI services under `profiles: ["ai"]` and the frontend under `profiles: ["ui"]`, so teammates can start the stack without them.

## Compose entry example

```yaml
  my-service:
    build: ./services/my-service
    restart: unless-stopped
    environment:
      SOME_SETTING: ${SOME_SETTING}
    depends_on:
      kafka-init:
        condition: service_completed_successfully
    networks:
      - backend
```
If your service needs files from outside its folder (for example `contracts/schemas`), build from the repo root like `services/streaming` does:
```yaml
    build:
      context: .
      dockerfile: services/my-service/Dockerfile
```
