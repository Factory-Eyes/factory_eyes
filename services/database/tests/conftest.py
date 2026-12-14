"""Tests need an EMPTY test database (they drop and recreate every table).
Set TEST_DATABASE_URL in .env, e.g. a second database 'factory_eyes_test' on the same server."""
import os
import pathlib
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


@pytest.fixture(scope="session")
def test_url():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    return url


@pytest.fixture(scope="session")
def alembic_cfg(test_url):
    os.environ["DATABASE_URL"] = test_url  # migrations/env.py reads this
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    return cfg


@pytest.fixture(scope="session")
def migrated(alembic_cfg):
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")
    return alembic_cfg


def ts(day, hour=0, minute=0):
    return datetime(2026, 4, day, hour, minute, tzinfo=UTC)
