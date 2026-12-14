"""Read functions ("repositories") for every entity. All filters are optional except where a
time range is required to stop someone pulling 1.6 million telemetry rows by accident.

Times are timezone-aware datetimes in UTC. Ranges are [start, end).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from factory_data.models import (
    Defect,
    EnergyReading,
    FaultEvent,
    Machine,
    MachineState,
    ProductionOrder,
    Shift,
    ShiftKpi,
    StopReason,
    TelemetryReading,
    WorkOrder,
)

# D3 columns the AI must predict. Hidden unless include_labels=True, so they never leak into features.
TELEMETRY_LABELS = ("fault_type", "health_index", "rul_min", "degradation_phase")
_PROVENANCE = ("source_file", "loaded_at")


def _between(stmt: Select, col, start: datetime | None, end: datetime | None) -> Select:
    if start is not None:
        stmt = stmt.where(col >= start)
    if end is not None:
        stmt = stmt.where(col < end)
    return stmt


# ---------- reference data ----------
def list_machines(s: Session) -> list[Machine]:
    return list(s.scalars(select(Machine).order_by(Machine.machine_code)))


def list_stop_reasons(s: Session) -> list[StopReason]:
    return list(s.scalars(select(StopReason).order_by(StopReason.stop_reason_code)))


def get_shift(s: Session, shift_id: str) -> Shift | None:
    return s.get(Shift, shift_id)


def list_shifts(s: Session, start: datetime | None = None, end: datetime | None = None) -> list[Shift]:
    stmt = _between(select(Shift), Shift.shift_start_ts_utc, start, end)
    return list(s.scalars(stmt.order_by(Shift.shift_start_ts_utc)))


# ---------- production (D4) ----------
def list_production_orders(s: Session, machine_code: str | None = None,
                           status: str | None = None) -> list[ProductionOrder]:
    stmt = select(ProductionOrder)
    if machine_code:
        stmt = stmt.where(ProductionOrder.machine_code == machine_code)
    if status:
        stmt = stmt.where(ProductionOrder.status == status)
    return list(s.scalars(stmt.order_by(ProductionOrder.actual_start_ts_utc)))


def shift_kpis(s: Session, machine_code: str | None = None, start: datetime | None = None,
               end: datetime | None = None) -> list[ShiftKpi]:
    """ElSewedy's per-shift counts (the inputs of the KPI engine), oldest first."""
    stmt = select(ShiftKpi).join(Shift)
    if machine_code:
        stmt = stmt.where(ShiftKpi.machine_code == machine_code)
    stmt = _between(stmt, Shift.shift_start_ts_utc, start, end)
    return list(s.scalars(stmt.order_by(Shift.shift_start_ts_utc, ShiftKpi.machine_code)))


def machine_states(s: Session, machine_code: str, start: datetime, end: datetime) -> list[MachineState]:
    stmt = select(MachineState).where(MachineState.machine_code == machine_code)
    stmt = _between(stmt, MachineState.start_ts_utc, start, end)
    return list(s.scalars(stmt.order_by(MachineState.start_ts_utc)))


# ---------- telemetry (D3) and energy (D7) ----------
def telemetry(s: Session, machine_code: str, start: datetime, end: datetime, resolution: str = "1min",
              include_labels: bool = False) -> list[dict[str, Any]]:
    """Sensor rows as dicts. Prediction targets are left out unless include_labels=True."""
    if resolution not in ("1min", "5s"):
        raise ValueError("resolution must be '1min' or '5s'")
    hidden = set(_PROVENANCE) | (set() if include_labels else set(TELEMETRY_LABELS))
    cols = [c for c in TelemetryReading.__table__.columns if c.name not in hidden]
    stmt = (select(*cols)
            .where(TelemetryReading.machine_code == machine_code,
                   TelemetryReading.resolution == resolution)
            .order_by(TelemetryReading.ts_utc))
    stmt = _between(stmt, TelemetryReading.ts_utc, start, end)
    return [dict(r) for r in s.execute(stmt).mappings()]


def energy(s: Session, machine_code: str, start: datetime, end: datetime) -> list[EnergyReading]:
    """15-minute energy rows. Reminder: total_kwh = extruder + chiller + compressed air; never sum all five."""
    stmt = select(EnergyReading).where(EnergyReading.machine_code == machine_code)
    stmt = _between(stmt, EnergyReading.interval_start_ts_utc, start, end)
    return list(s.scalars(stmt.order_by(EnergyReading.interval_start_ts_utc)))


# ---------- quality (D5) ----------
def defects(s: Session, machine_code: str | None = None, start: datetime | None = None,
            end: datetime | None = None, defect_family: str | None = None) -> list[Defect]:
    stmt = select(Defect)
    if machine_code:
        stmt = stmt.where(Defect.machine_code == machine_code)
    if defect_family:
        stmt = stmt.where(Defect.defect_family == defect_family)
    stmt = _between(stmt, Defect.detected_ts_utc, start, end)
    return list(s.scalars(stmt.order_by(Defect.detected_ts_utc)))


# ---------- maintenance (D6) ----------
def fault_events(s: Session, machine_code: str | None = None, start: datetime | None = None,
                 end: datetime | None = None) -> list[FaultEvent]:
    stmt = select(FaultEvent)
    if machine_code:
        stmt = stmt.where(FaultEvent.machine_code == machine_code)
    stmt = _between(stmt, FaultEvent.detected_ts_utc, start, end)
    return list(s.scalars(stmt.order_by(FaultEvent.detected_ts_utc)))


def work_orders(s: Session, machine_code: str | None = None, start: datetime | None = None,
                end: datetime | None = None) -> list[WorkOrder]:
    stmt = select(WorkOrder)
    if machine_code:
        stmt = stmt.where(WorkOrder.machine_code == machine_code)
    stmt = _between(stmt, WorkOrder.reported_ts_utc, start, end)
    return list(s.scalars(stmt.order_by(WorkOrder.reported_ts_utc)))


def work_order_for_fault(s: Session, fault_event_id: str) -> WorkOrder | None:
    """The work order raised for a fault, if any (0..1 to 0..1 in ElSewedy's data)."""
    return s.scalar(select(WorkOrder).where(WorkOrder.fault_event_id == fault_event_id))
