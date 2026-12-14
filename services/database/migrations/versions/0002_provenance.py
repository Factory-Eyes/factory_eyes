"""Provenance on every raw record (plan W1: "provenance column on every raw record").

source_file = the ElSewedy CSV file (or Kafka topic, later) the row came from.
loaded_at   = when the row entered the database.

Revision ID: 0002_provenance
Revises: 0001_schema_v3
Create Date: 2026-12-14
"""
from alembic import op

revision = "0002_provenance"
down_revision = "0001_schema_v3"
branch_labels = None
depends_on = None

TABLES = ["machine", "shift", "stop_reason", "production_order", "machine_state", "shift_kpi",
          "fault_event", "work_order", "defect", "energy_reading", "telemetry_reading"]


def upgrade() -> None:
    for t in TABLES:
        op.execute(f"ALTER TABLE {t} ADD COLUMN source_file TEXT, "
                   f"ADD COLUMN loaded_at TIMESTAMPTZ NOT NULL DEFAULT now()")


def downgrade() -> None:
    for t in TABLES:
        op.execute(f"ALTER TABLE {t} DROP COLUMN source_file, DROP COLUMN loaded_at")
