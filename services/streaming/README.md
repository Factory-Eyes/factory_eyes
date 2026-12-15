# services/streaming: edge gateway + simulated clock

Owner: Sama Sameh (D). One image, two containers (`edge-gateway` and `clock`).
Decisions: ADR 0005 (who writes `global_ts`), ADR 0006 (HTTP batch ingest).

## Edge gateway

The single door from the factory floor into Kafka.

| Endpoint | What it does |
|---|---|
| `POST /v1/events` | Accepts one envelope or a list. Per event: drops any producer-written `gateway` block, replaces NaN/Infinity with `null` (flagged), rejects events without `global_ts`, with an event type not produced at the edge, or that break the contract (they go to `dead-letter` with the reason), adds `gateway.ingest_ts`, `gateway_id`, `quality_flags`. |
| `GET /health` | `{"status": "ok", "buffered": <events waiting>, "kafka_ok": <last delivery succeeded>}` |

Response to `POST /v1/events` (always 200 for a readable batch):
```json
{"accepted": 2, "rejected": 1, "results": [
  {"index": 0, "status": "accepted", "event_id": "..."},
  {"index": 1, "status": "rejected", "reason_code": "missing_global_ts", "detail": "..."}]}
```
Other answers: `400` body is not JSON (also dead-lettered), `413` batch too large, `503` buffer full (retry after 5 s).

**No data loss:** events are written to a SQLite outbox (`/data/buffer.db`, volume `gateway-buffer`) before the answer is sent. A background forwarder sends them to Kafka in order and deletes each one only after Kafka confirms delivery. If Kafka is down, events wait in the outbox, also across gateway restarts.

| Variable | Default | Meaning |
|---|---|---|
| `GATEWAY_ID` | `gateway-01` | Written into `gateway.gateway_id` and as the dead-letter `source` |
| `KAFKA_BOOTSTRAP` | `kafka:9092` | Kafka address |
| `CLOCK_URL` | (none: wall clock) | Clock service used for `ingest_ts` |
| `GATEWAY_ALLOWED_TYPES` | `telemetry,shift-events,vision` | Event types accepted at the edge |
| `GATEWAY_BUFFER_PATH` | `/data/buffer.db` | Outbox file |
| `GATEWAY_BUFFER_MAX` | `1000000` | Max buffered events before answering 503 |
| `GATEWAY_BATCH_MAX` | `5000` | Max events per request |
| `CONTRACTS_DIR` | `contracts/schemas` | JSON schemas (copied into the image) |

## Simulated clock

| Endpoint | What it does |
|---|---|
| `GET /v1/now?source=X` | `now_us` and `speed`; with `source`, also `skew_us` and `source_now_us` |
| `GET /v1/config` | `start_us`, `speed`, `seed`, `skew_ms_range` |
| `GET /v1/skew/{source}` | That source's fixed skew |
| `POST /v1/control` | `{"start_us": ..., "speed": ...}`: restart at a scenario's start time and/or change speed |
| `GET /health` | Liveness |

Factory time = `start_us` + real elapsed time x `speed`. Speed `0` freezes the clock at the start (fast-forward evaluation runs: the simulator computes `global_ts = start + SimPy time + skew` itself). Each source's skew is between 20 and 300 ms with a random sign, and depends only on `CLOCK_SEED` and the source name, so the same seed always gives the same skews.

Settings: `CLOCK_SPEED` (1), `CLOCK_SEED` (42), `CLOCK_START_US` (empty = now), `CLOCK_SKEW_MIN_MS` (20), `CLOCK_SKEW_MAX_MS` (300).

## Run the tests

```bash
cd services/streaming
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -v
```
The tests use a fake Kafka publisher, so no Kafka is needed. They cover: accept and stamp, reject without `global_ts`, contract violations, label leakage, NaN replacement, mixed batches, refusing non-edge topics, a faked gateway block, bad JSON, the outage buffer (no loss, same order), back-pressure (503) and the clock.

## Send a test event in the running stack

```bash
docker run --rm -i --network factory-eyes_backend curlimages/curl -s \
  -X POST http://edge-gateway:8000/v1/events -H "Content-Type: application/json" \
  --data-binary @- < contracts/examples/valid/telemetry-production.json
```
