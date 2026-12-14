# ADR 0001: Use SeaweedFS instead of MinIO for object storage

**Status:** Proposed (team review at the W1 meeting)
**Date:** 2026-12-13
**Author:** Sama Sameh (D)

## Context
The plan and LLD name MinIO as the object store for defect images.
In 2025, MinIO stopped publishing official Docker images for its free
community edition, and in December 2025 it put the community repository
into maintenance mode (no new features, security fixes case by case).
The project runs until April 2027 and needs a maintained image.

## Decision
Use SeaweedFS (Apache 2.0) through its S3-compatible API.

## Consequences
- Services use standard S3 clients (e.g. boto3); switching storage later
  only changes the endpoint, not the code.
- One container (`weed server -s3`), private on the backend network.
- Login keys come from `.env`; anonymous access is disabled.
- LLD §3.2 / §10 references to "MinIO" should read "object store (SeaweedFS)".
