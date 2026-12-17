"""Drop the users table: logins now go through Keycloak (single sign-on), which keeps its own
users and passwords. Nothing reads this table any more.

To link app data to a person later (e.g. who acknowledged an alert), store the Keycloak user id
(`sub` in the token) or the username as plain text on that row.

Revision ID: 0004_drop_users
Revises: 0003_users
Create Date: 2026-12-17
"""
from alembic import op

revision = "0004_drop_users"
down_revision = "0003_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS users")


def downgrade() -> None:
    op.execute("""
    CREATE TABLE users (
        username      TEXT PRIMARY KEY CHECK (username = lower(username) AND length(username) > 0),
        name          TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        role          TEXT NOT NULL CHECK (role IN ('operator', 'engineer', 'management', 'admin')),
        active        BOOLEAN NOT NULL DEFAULT true,
        created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
    );
    """)
