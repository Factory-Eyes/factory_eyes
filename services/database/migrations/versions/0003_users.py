"""Users table for the auth service (B1 logic, B2 storage).

Only password hashes are stored, never passwords. Roles are the four from LLD 8.2.

Revision ID: 0003_users
Revises: 0002_provenance
Create Date: 2026-12-14
"""
from alembic import op

revision = "0003_users"
down_revision = "0002_provenance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE users (
        username      TEXT PRIMARY KEY CHECK (username = lower(username) AND length(username) > 0),
        password_hash TEXT NOT NULL,
        role          TEXT NOT NULL CHECK (role IN ('operator', 'maintenance_quality_engineer',
                                                    'plant_management', 'admin')),
        active        BOOLEAN NOT NULL DEFAULT true,
        created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
    );
    """)


def downgrade() -> None:
    op.execute("DROP TABLE users")
