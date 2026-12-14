"""Repositories and writers on a small made-up dataset (no ElSewedy data in git)."""
from decimal import Decimal

import pytest
from sqlalchemy import text

from factory_data import repositories as repo
from factory_data import session_scope, writers
from factory_data.models import Machine, ProductionOrder, Shift, ShiftKpi, StopReason
from tests.conftest import ts


@pytest.fixture(scope="module")
def db(migrated, test_url):
    with session_scope(test_url) as s:
        s.execute(text("TRUNCATE machine, shift, stop_reason CASCADE"))
        s.add_all([Machine(machine_code="M1", source_file="test"), Machine(machine_code="M2", source_file="test"),
                   StopReason(stop_reason_code="SR-00", description="Running", state="RUNNING", heaters_on=True),
                   StopReason(stop_reason_code="SR-01", description="Breakdown", state="DOWN", heaters_on=True),
                   Shift(shift_id="D1-A", shift_code="A", shift_start_ts_utc=ts(1, 4), shift_length_min=480),
                   Shift(shift_id="D2-A", shift_code="A", shift_start_ts_utc=ts(2, 4), shift_length_min=480)])
        s.flush()
        s.add_all([ProductionOrder(order_id="O1", machine_code="M1", product_code="P1"),
                   ShiftKpi(shift_id="D1-A", machine_code="M1", planned_busy_time_min=450, oee=Decimal("0.68")),
                   ShiftKpi(shift_id="D2-A", machine_code="M1", planned_busy_time_min=450, oee=Decimal("0.70")),
                   ShiftKpi(shift_id="D1-A", machine_code="M2", planned_busy_time_min=450, oee=Decimal("0.75"))])
        s.flush()
        rows = [{"ts_utc": ts(1, 4, m), "machine_code": "M1", "resolution": "1min", "shift_id": "D1-A",
                 "stop_reason_code": "SR-00", "order_id": "O1", "melt_temp_c": 210 + m,
                 "health_index": 0, "fault_type": "NONE"} for m in range(10)]
        assert writers.write_telemetry(s, rows, source="test") == 10
        assert writers.write_telemetry(s, rows, source="test") == 0     # duplicates skipped
        fault = {"fault_event_id": "F1", "machine_code": "M1", "fault_type": "BEARING",
                 "detected_ts_utc": ts(1, 6), "stop_reason_code": "SR-01"}
        writers.write_fault_events(s, [fault], source="test")
        writers.write_work_orders(s, [{"wo_id": "W1", "machine_code": "M1", "wo_type": "CORRECTIVE",
                                       "fault_event_id": "F1", "reported_ts_utc": ts(1, 6)}], source="test")
    return test_url


def test_machines_and_shifts(db):
    with session_scope(db) as s:
        assert [m.machine_code for m in repo.list_machines(s)] == ["M1", "M2"]
        assert [x.shift_id for x in repo.list_shifts(s, start=ts(2))] == ["D2-A"]


def test_shift_kpis_filter_and_order(db):
    with session_scope(db) as s:
        rows = repo.shift_kpis(s, machine_code="M1")
        assert [(r.shift_id, float(r.oee)) for r in rows] == [("D1-A", 0.68), ("D2-A", 0.70)]


def test_telemetry_hides_labels_by_default(db):
    with session_scope(db) as s:
        rows = repo.telemetry(s, "M1", ts(1, 4, 2), ts(1, 4, 5))
        assert [float(r["melt_temp_c"]) for r in rows] == [212, 213, 214]
        assert "health_index" not in rows[0] and "source_file" not in rows[0]
        labelled = repo.telemetry(s, "M1", ts(1, 4), ts(1, 5), include_labels=True)
        assert len(labelled) == 10 and "health_index" in labelled[0]
        with pytest.raises(ValueError):
            repo.telemetry(s, "M1", ts(1), ts(2), resolution="10s")


def test_fault_to_work_order(db):
    with session_scope(db) as s:
        assert repo.work_order_for_fault(s, "F1").wo_id == "W1"
        assert repo.work_order_for_fault(s, "nope") is None
        assert [f.fault_event_id for f in repo.fault_events(s, machine_code="M1")] == ["F1"]


def test_provenance_recorded(db):
    with session_scope(db) as s:
        assert s.scalar(text("SELECT DISTINCT source_file FROM telemetry_reading")) == "test"


def test_big_collections_never_load_by_accident(db):
    with session_scope(db) as s:
        m = s.get(Machine, "M1")
        with pytest.raises(Exception, match="raise"):
            _ = m.telemetry_reading
