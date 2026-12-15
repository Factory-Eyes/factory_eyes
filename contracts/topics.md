# Kafka topics: contracts v1

Status: DRAFT for review (B1 main reviewer; each consumer approves its topics).
Every message uses the envelope in `schemas/envelope.schema.json`.
`event_type` in the envelope equals the topic name.

| Topic | Payload schema | Producers | Consumers | Message key | Partitions | Retention |
|---|---|---|---|---|---|---|
| `telemetry` | `telemetry.schema.json` | B1 generators (via gateway) | A2, B1, B2 | `machine_id` | 3 | 14 d |
| `vision` | `vision.schema.json` | A1 vision service | B1, B2, F | `line_id` | 3 | 14 d |
| `shift-events` | `shift-events.schema.json` | B1 generators (via gateway) | B2, B1 | `line_id` | 3 | 14 d |
| `aligned-context` | `aligned-context.schema.json` | B1 alignment | A2 | `line_id` | 3 | 14 d |
| `recommendations` | `recommendations.schema.json` | B2 decision | F, A1, B2 | `line_id` | 3 | 14 d |
| `dead-letter` | `dead-letter.schema.json` | D gateway, B1 alignment | D, B1 | `source` | 1 | 30 d |

## Rules
- `global_ts` is mandatory: integer microseconds since 1970-01-01 UTC, written
  by the source (with its simulated clock error). The gateway rejects events
  without it and adds `gateway.ingest_ts` (arrival time).
- Delivery is at-least-once: consumers ignore repeated `event_id`s.
- Adding an optional field = MINOR version (1.0 → 1.1).
  Renaming/removing a field = MAJOR version (2.0) and needs every consumer's approval.
- Images never travel on Kafka: only object-store links (`s3://...`).
- Ground truth never travels on Kafka: a scenario's true answers (fault type,
  health index, RUL, degradation phase, defect-to-cause links) are written to a
  separate ground-truth file per run, used only by the evaluation.
- Sources send edge events (telemetry, shift-events, vision) to the gateway by
  HTTP (ADR 0006); the gateway writes `gateway.ingest_ts` (ADR 0005).

## Open questions (to confirm in review)
- `aligned-context` payload: B1 to define (draft only in v1).
- `recommendations` payload: B2 to define (draft only in v1).
