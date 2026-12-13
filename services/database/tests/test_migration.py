"""Migration goes up, down and up again and creates the 11 v3 tables. Uses DATABASE_URL from .env.

Run on an EMPTY test database only: downgrade drops every table.
"""
import os
import pathlib

from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect

ROOT = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
URL = os.environ.get("TEST_DATABASE_URL") or os.environ["DATABASE_URL"]
EXPECTED = {"machine", "shift", "stop_reason", "production_order", "machine_state", "shift_kpi",
            "fault_event", "work_order", "defect", "energy_reading", "telemetry_reading"}


def cfg():
    c = Config(str(ROOT / "alembic.ini"))
    c.set_main_option("script_location", str(ROOT / "migrations"))
    os.environ["DATABASE_URL"] = URL
    return c


def tables():
    return set(inspect(create_engine(URL)).get_table_names()) - {"alembic_version"}


def test_up_down_up():
    c = cfg()
    command.upgrade(c, "head")
    assert EXPECTED <= tables()
    command.downgrade(c, "base")
    assert not (EXPECTED & tables())
    command.upgrade(c, "head")
    assert EXPECTED <= tables()
