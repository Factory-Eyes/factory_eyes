# ADR 0002: Use Qdrant instead of pgvector for vector search

**Status:** Proposed (team review; A1 owns the assistant)
**Date:** 2026-12-14
**Author:** Sama Sameh (D)

## Context
The plan lists pgvector (inside PostgreSQL) for the assistant's vector store
(LLD §9.7, used from W13). The team prefers a dedicated vector database.

## Decision
Use Qdrant (Apache 2.0) as a separate container for vector search.
PostgreSQL uses the official postgres image (no pgvector).

## Consequences
- One more container (RAM, volume, backup in W7).
- The assistant uses Qdrant's API/client instead of SQL for retrieval;
  KPI, defect and recommendation records still come from PostgreSQL.
- API key required; private on the backend network; telemetry disabled.
- To confirm with A1 before W13: embedding size, collection layout.
