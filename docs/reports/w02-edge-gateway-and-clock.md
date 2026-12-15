# Week 2 report: edge gateway and simulated clock

**Owner:** Sama Sameh (D, DevOps)
**Week:** W2 (plan: Dec 20–26, 2026), done early on Dec 15, 2026
**Branch / PR:** `feat/streaming-gateway` / PR #___
**Status:** Done, pending review by Mariam Mohamed (B1)

## 1. Goal (from the execution plan)

> Edge gateway that validates and stamps `global_ts`, rejects events without it, clips NaN,
> and buffers locally during a Kafka outage. Simulated clock service with configurable
> per-source skew.
>
> **Done when:** unstamped events are rejected; the buffer replay test passes.
> **Hand-off:** gateway and clock to B1, A1, A2.

## 2. What was built

| Part | Where | What it does |
|---|---|---|
| Edge gateway | `services/streaming/streaming/gateway/` | `POST /v1/events` (one event or a batch). Removes producer-written `gateway` blocks, replaces NaN/Infinity with `null` (flagged), rejects events without `global_ts`, with a non-edge type, or that break the contract (sent to `dead-letter` with the reason), adds `gateway.ingest_ts`, `gateway_id`, `quality_flags`, and writes everything to a SQLite outbox before answering. A background forwarder sends to Kafka in order and deletes each event only after Kafka confirms delivery. |
| Simulated clock | `services/streaming/streaming/clock/app.py` | Factory time = start + elapsed × speed (1x, 10–60x, or 0 = frozen for fast-forward runs). Fixed skew per source (20–300 ms, random sign) from a seed, so runs are reproducible. `POST /v1/control` restarts the clock at a scenario's start time. |
| Docker image | `services/streaming/Dockerfile` | One image, two containers (`edge-gateway`, `clock`). Python 3.11-slim, non-root user, healthcheck on `/health`, contracts copied in. |
| Compose | `docker-compose.yml` | `clock` and `edge-gateway` on the private `backend` network, no ports. Gateway starts after the clock is healthy and the Kafka topics exist. Volume `gateway-buffer` keeps the outbox across restarts. |
| CI | `.github/workflows/ci.yml` | New `tests` job (pytest in every service with a `tests/` folder) and `docker-build` job (builds every image in compose). |
| Dockerfile template (W3) | `infra/templates/` | Template for Python services and a guide with the review rules. |
| Docs | `services/streaming/README.md`, ADR 0005, ADR 0006, `contracts/topics.md` | How to run and use the services, and the decisions below. |

## 3. Decisions

| Decision | Why | Record |
|---|---|---|
| The source writes `global_ts`; the gateway rejects events without it and adds `ingest_ts` | LLD §4.3 says both "the gateway stamps" and "events without it are rejected". The source's skew must stay in the data so B1's Time Alignment Service has something to correct. Buffering and replay must not change event times. | ADR 0005 (agreed with B1) |
| Sources send by HTTP POST, in batches | Sources need no Kafka client; one place validates edge events; batches handle fast-forward evaluation runs | ADR 0006 (agreed with B1) |
| Outbox on disk before answering, delete only after Kafka confirms | "No data loss" during a Kafka outage or a gateway restart (LLD §15.2, §16.2) | ADR 0006 |
| Full buffer answers 503 + Retry-After | Back-pressure instead of silently dropping events | ADR 0006 |
| Only `telemetry`, `shift-events`, `vision` accepted at the edge | `aligned-context` and `recommendations` are produced inside the system; `dead-letter` is produced by the gateway | `GATEWAY_ALLOWED_TYPES` setting |
| Ground truth (fault type, health index, RUL...) never travels on Kafka | Avoids label leakage; kept in a separate file per run for evaluation (suggested by B1) | `contracts/topics.md` |

Inputs from B1 (Dec 15): events per second about 1–5 at 1x, 60–300 at 60x, thousands per second in fast-forward runs; the simulator follows the clock (reads start time and speed at scenario start).

## 4. Tests

### 4.1 Unit tests (20, fake Kafka, Python 3.11)

Run: `cd services/streaming && pytest -v`

| Requirement | Test |
|---|---|
| Valid event accepted, stamped, sent with the right key | `test_valid_event_is_accepted_stamped_and_sent` |
| **Event without `global_ts` rejected and dead-lettered** | `test_event_without_global_ts_is_rejected_and_dead_lettered` |
| Contract violation dead-lettered with the reason | `test_contract_violation_is_dead_lettered_with_reason` |
| Label columns blocked | `test_label_columns_are_rejected` |
| NaN replaced and flagged | `test_nan_is_replaced_and_flagged` |
| Mixed batch handled per event | `test_batch_with_good_and_bad_events` |
| Non-edge topics refused | `test_topics_not_produced_at_the_edge_are_refused` |
| Producer cannot fake the gateway block | `test_producer_cannot_fake_the_gateway_block` |
| Bad JSON → 400 + dead-letter | `test_bad_json_returns_400_and_is_dead_lettered` |
| **Kafka outage: buffered, then replayed in order, no loss** | `test_kafka_outage_buffers_and_replays_in_order_without_loss` |
| Full buffer → 503 | `test_full_buffer_refuses_with_503` |
| Batch too large → 413 | `test_batch_too_large_returns_413` |
| NaN cleaning details | `test_cleaning.py` (2 tests) |
| Clock: reproducible skew, range, speed, control | `test_clock.py` (6 tests) |

Result: `20 passed` (date: ______)

### 4.2 Integration tests (real stack: Kafka 4.4.0 in compose)

| # | Test | Expected | Result |
|---|---|---|---|
| 1 | `clock` and `edge-gateway` start | Both `(healthy)` | ☐ |
| 2 | `GET clock:8000/v1/now?source=...` | `now_us`, `speed`, `skew_us`, `source_now_us` | ☐ |
| 3 | POST a valid telemetry event | `accepted: 1`; event on `telemetry` with a `gateway` block | ☐ |
| 4 | POST an event without `global_ts` | `rejected: 1`, `missing_global_ts`; event on `dead-letter` | ☐ |
| 5 | Stop Kafka, POST 3 events | All accepted; `/health` shows `buffered: 3`, `kafka_ok: false` | ☐ |
| 6 | Start Kafka again | `/health` shows `buffered: 0`, `kafka_ok: true`; events on `telemetry` | ☐ |

### 4.3 CI

| Job | Result |
|---|---|
| lint, repo-hygiene, compose-check, contracts | ☐ |
| tests (new) | ☐ |
| docker-build (new) | ☐ |

## 5. Problems found and fixed

| Problem | Cause | Fix |
|---|---|---|
| `fastapi==0.168.0` would not install on the VM | Ubuntu 22.04 ships Python 3.10; FastAPI 0.163+ needs 3.11. The project, images and CI use 3.11. | Installed Python 3.11 next to 3.10 (deadsnakes PPA) for the service's venv. Versions in `requirements.txt` unchanged. |
| `clock` container crashed at start (`IndexError: 3`) | `settings.py` looked for `contracts/schemas` exactly 3 folders up. True in the repo, but in the image the file is only 2 folders deep (`/app/streaming/`). Unit tests passed because they run in the repo layout. | `settings.py` now walks up until it finds `contracts/schemas`. Tested in both layouts, then in the real container. Lesson: always test the real image before pushing. |

## 6. How to run it

See `services/streaming/README.md`. Short version:

```bash
docker compose up -d --build clock edge-gateway
docker run --rm -i --network factory-eyes_backend curlimages/curl -s \
  -X POST http://edge-gateway:8000/v1/events -H "Content-Type: application/json" \
  --data-binary @- < contracts/examples/valid/telemetry-production.json
```

## 7. Hand-off

| To | What |
|---|---|
| B1 (Mariam Mohamed) | Send events to `POST http://edge-gateway:8000/v1/events`. Clock: `GET /v1/config`, `GET /v1/skew/{source}`, `POST /v1/control`. |
| A1 (Mariam Samir) | Vision events go through the same endpoint (`event_type: "vision"`). |
| A2 (Farah) | Reads `telemetry` from Kafka as before; every event now has `gateway.ingest_ts` and `quality_flags`. |
| Everyone | Dockerfile template in `infra/templates/`; CI now runs every service's tests and builds every image. Python 3.11 for local tests. |

## 8. Open items

- ML Dockerfile template (W3): waiting for A1 and A2's library list
- Kafka topic permissions plan (W3)
- Shared contract-validation helper so services that write directly to Kafka (alignment, decision) can check their output
- Add the `health` topic before W4 (waiting for A2's format)
- Setup guide (W3): include the Python 3.11 note for Ubuntu 22.04
