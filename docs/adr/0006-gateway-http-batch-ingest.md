# ADR 0006: Sources send events to the gateway by HTTP POST, in batches

**Status:** Accepted (agreed with B1, 2026-12-15)
**Date:** 2026-12-15
**Author:** Sama Sameh (D)

## Context
The simulator (B1) produces telemetry, shift and image events. It runs at 1x for
live demos, 10x-60x for tests and "as fast as possible" for evaluation runs
(thousands of events per second).

## Decision
- Sources call `POST /v1/events` on the edge gateway with one envelope or a list
  (a batch, e.g. once per simulated second).
- The gateway is the only component at the edge with a Kafka client, and the
  single place that validates edge events against the contracts.
- Accepted and rejected events are written to a local SQLite outbox first and
  forwarded to Kafka in order; nothing is lost during a Kafka outage.
- When the outbox is full the gateway answers 503 with Retry-After
  (back-pressure) instead of dropping events.

## Consequences
- Sources need no Kafka client; any language can send events.
- One HTTP hop and one disk write per batch: batches keep fast-forward runs efficient.
- Delivery to Kafka is at-least-once; consumers de-duplicate on `event_id`.
