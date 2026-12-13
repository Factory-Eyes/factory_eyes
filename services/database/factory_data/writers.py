"""Database writers. The Kafka consumers (once Sama's topics and event contracts v1 exist) call
these with already-validated rows; the CSV loader is the other writer.

Every write is an insert that skips rows whose primary key already exists, so a message delivered
twice by Kafka never creates a duplicate. Each row records where it came from in source_file.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from factory_data.models import (
    Base,
    Defect,
    EnergyReading,
    FaultEvent,
    MachineState,
    TelemetryReading,
    WorkOrder,
)


def insert_rows(s: Session, model: type[Base], rows: Iterable[Mapping[str, Any]], source: str) -> int:
    """Insert rows into model's table, skipping existing keys. Returns how many were new."""
    data = [{**r, "source_file": source} for r in rows]
    if not data:
        return 0
    first_key = next(iter(model.__table__.primary_key.columns))
    stmt = insert(model).values(data).on_conflict_do_nothing().returning(first_key)
    return len(s.execute(stmt).all())


def write_telemetry(s: Session, rows: Iterable[Mapping[str, Any]], source: str) -> int:
    return insert_rows(s, TelemetryReading, rows, source)


def write_energy(s: Session, rows: Iterable[Mapping[str, Any]], source: str) -> int:
    return insert_rows(s, EnergyReading, rows, source)


def write_machine_states(s: Session, rows: Iterable[Mapping[str, Any]], source: str) -> int:
    return insert_rows(s, MachineState, rows, source)


def write_defects(s: Session, rows: Iterable[Mapping[str, Any]], source: str) -> int:
    return insert_rows(s, Defect, rows, source)


def write_fault_events(s: Session, rows: Iterable[Mapping[str, Any]], source: str) -> int:
    return insert_rows(s, FaultEvent, rows, source)


def write_work_orders(s: Session, rows: Iterable[Mapping[str, Any]], source: str) -> int:
    return insert_rows(s, WorkOrder, rows, source)
