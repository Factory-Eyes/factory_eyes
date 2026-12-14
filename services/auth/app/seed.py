"""Create the four demo users (one per role) in the database.

Usage (from services/auth, with DATABASE_URL and AUTH_DEMO_PASSWORD set):
    python -m app.seed

Safe to run again: existing users are skipped, never changed.
For local development and demos only. Real users are created by an admin
through POST /api/v1/auth/users.
"""
import os
import sys

from .users import DbUserStore, seed_demo_users


def main() -> int:
    url = os.environ.get("DATABASE_URL")
    password = os.environ.get("AUTH_DEMO_PASSWORD")
    if not url or not password:
        print("Set DATABASE_URL and AUTH_DEMO_PASSWORD first.", file=sys.stderr)
        return 1
    if len(password) < 10:
        print("AUTH_DEMO_PASSWORD must be at least 10 characters.", file=sys.stderr)
        return 1
    created, skipped = seed_demo_users(DbUserStore(url), password)
    print(f"created: {', '.join(created) or 'none'}")
    print(f"already there (skipped): {', '.join(skipped) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
