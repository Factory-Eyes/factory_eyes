# ADR 0005: The source writes global_ts; the gateway checks it and adds ingest_ts

**Status:** Accepted (agreed with B1, 2026-12-15)
**Date:** 2026-12-15
**Author:** Sama Sameh (D)

## Context
LLD §4.3 says the edge gateway "stamps each event with global_ts" and that
"events without global_ts are rejected". Both cannot be literally true. The Time
Alignment Service (B1) also needs each source's simulated clock error to stay in
the data, so the correction is actually tested.

## Decision
- The **source** writes `global_ts`: the factory time of the observation, from the
  simulated clock, including that source's fixed skew.
- The **gateway** rejects events without `global_ts` (they go to `dead-letter`)
  and adds `gateway.ingest_ts` (arrival time on the factory clock, no skew).

## Consequences
- Every event carries both times: when it happened and when the system received it.
- Buffering during a Kafka outage does not change event times.
- Replays keep their original times.
