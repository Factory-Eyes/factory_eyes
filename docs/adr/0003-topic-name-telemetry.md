# ADR 0003: Name the sensor topic "telemetry" instead of "vibration"

**Status:** Proposed (contracts v1 review)
**Date:** 2026-12-14
**Author:** Sama Sameh (D)

## Context
LLD §4.2 names the sensor topic `vibration`. The topic actually carries all
machine channels: vibration, current, temperatures, pressure and energy
(see the D3 columns). The execution plan asks the team to decide the name once.

## Decision
Name the topic `telemetry`.

## Consequences
- The name matches the content; consumers (A2, B1, B2) subscribe to `telemetry`.
- LLD §4.2 and the sequence diagrams should read `telemetry`.
