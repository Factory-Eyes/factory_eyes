"""Migrations go up, down and up again and create the 11 v3 tables with provenance columns."""
from alembic import command
from sqlalchemy import create_engine, inspect

EXPECTED = {"machine", "shift", "stop_reason", "production_order", "machine_state", "shift_kpi",
            "fault_event", "work_order", "defect", "energy_reading", "telemetry_reading"}


def tables(url):
    return set(inspect(create_engine(url)).get_table_names()) - {"alembic_version"}


def test_up_down_up(alembic_cfg, test_url):
    command.upgrade(alembic_cfg, "head")
    assert EXPECTED <= tables(test_url)
    assert "users" not in tables(test_url)   # dropped in 0004 (Keycloak owns users)
    command.downgrade(alembic_cfg, "base")
    assert not (EXPECTED & tables(test_url))
    command.upgrade(alembic_cfg, "head")
    assert EXPECTED <= tables(test_url)


def test_every_table_has_provenance(migrated, test_url):
    insp = inspect(create_engine(test_url))
    for t in EXPECTED:
        cols = {c["name"] for c in insp.get_columns(t)}
        assert {"source_file", "loaded_at"} <= cols, t
