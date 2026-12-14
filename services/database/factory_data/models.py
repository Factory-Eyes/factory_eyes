"""SQLAlchemy classes for the 11 Factory Eyes tables (ERD v3 + provenance columns).

One class per table, same names as the ElSewedy CSV headers. Generated from the migrated database
with sqlacodegen, then checked by tests/test_models_match_db.py so the classes and the migrations
can never drift apart. If you add a migration, regenerate or edit this file in the same PR.

One-to-many lists (e.g. Machine.telemetry_reading) are lazy="raise": touching them raises an error
instead of silently loading millions of rows. Use the functions in factory_data.repositories.
"""
import datetime
import decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Machine(Base):
    __tablename__ = 'machine'
    __table_args__ = (
        PrimaryKeyConstraint('machine_code', name='machine_pkey'),
    )

    machine_code: Mapped[str] = mapped_column(Text, primary_key=True)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    source_file: Mapped[str | None] = mapped_column(Text)

    energy_reading: Mapped[list['EnergyReading']] = relationship('EnergyReading', back_populates='machine', lazy='raise')
    fault_event: Mapped[list['FaultEvent']] = relationship('FaultEvent', back_populates='machine', lazy='raise')
    production_order: Mapped[list['ProductionOrder']] = relationship('ProductionOrder', back_populates='machine', lazy='raise')
    shift_kpi: Mapped[list['ShiftKpi']] = relationship('ShiftKpi', back_populates='machine', lazy='raise')
    machine_state: Mapped[list['MachineState']] = relationship('MachineState', back_populates='machine', lazy='raise')
    telemetry_reading: Mapped[list['TelemetryReading']] = relationship('TelemetryReading', back_populates='machine', lazy='raise')
    work_order: Mapped[list['WorkOrder']] = relationship('WorkOrder', back_populates='machine', lazy='raise')
    defect: Mapped[list['Defect']] = relationship('Defect', back_populates='machine', lazy='raise')


class Shift(Base):
    __tablename__ = 'shift'
    __table_args__ = (
        PrimaryKeyConstraint('shift_id', name='shift_pkey'),
    )

    shift_id: Mapped[str] = mapped_column(Text, primary_key=True)
    shift_code: Mapped[str] = mapped_column(Text, nullable=False)
    shift_start_ts_utc: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False)
    shift_length_min: Mapped[int] = mapped_column(Integer, nullable=False)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    source_file: Mapped[str | None] = mapped_column(Text)

    energy_reading: Mapped[list['EnergyReading']] = relationship('EnergyReading', back_populates='shift', lazy='raise')
    shift_kpi: Mapped[list['ShiftKpi']] = relationship('ShiftKpi', back_populates='shift', lazy='raise')
    machine_state: Mapped[list['MachineState']] = relationship('MachineState', back_populates='shift', lazy='raise')
    telemetry_reading: Mapped[list['TelemetryReading']] = relationship('TelemetryReading', back_populates='shift', lazy='raise')
    defect: Mapped[list['Defect']] = relationship('Defect', back_populates='shift', lazy='raise')


class StopReason(Base):
    __tablename__ = 'stop_reason'
    __table_args__ = (
        PrimaryKeyConstraint('stop_reason_code', name='stop_reason_pkey'),
    )

    stop_reason_code: Mapped[str] = mapped_column(Text, primary_key=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    heaters_on: Mapped[bool] = mapped_column(Boolean, nullable=False)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    loss_category: Mapped[str | None] = mapped_column(Text)
    source_file: Mapped[str | None] = mapped_column(Text)

    fault_event: Mapped[list['FaultEvent']] = relationship('FaultEvent', back_populates='stop_reason', lazy='raise')
    machine_state: Mapped[list['MachineState']] = relationship('MachineState', back_populates='stop_reason', lazy='raise')
    telemetry_reading: Mapped[list['TelemetryReading']] = relationship('TelemetryReading', back_populates='stop_reason', lazy='raise')
    work_order: Mapped[list['WorkOrder']] = relationship('WorkOrder', back_populates='stop_reason', lazy='raise')


class EnergyReading(Base):
    __tablename__ = 'energy_reading'
    __table_args__ = (
        ForeignKeyConstraint(['machine_code'], ['machine.machine_code'], name='energy_reading_machine_code_fkey'),
        ForeignKeyConstraint(['shift_id'], ['shift.shift_id'], name='energy_reading_shift_id_fkey'),
        PrimaryKeyConstraint('machine_code', 'interval_start_ts_utc', name='energy_reading_pkey')
    )

    interval_start_ts_utc: Mapped[datetime.datetime] = mapped_column(DateTime(True), primary_key=True)
    machine_code: Mapped[str] = mapped_column(Text, primary_key=True)
    shift_id: Mapped[str] = mapped_column(Text, nullable=False)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    extruder_kwh: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    heater_kwh: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    drive_and_aux_kwh: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    chiller_kwh_allocated: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    compressed_air_kwh_allocated: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    produced_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    running_min: Mapped[int | None] = mapped_column(Integer)
    total_kwh: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    kwh_per_km: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    source_file: Mapped[str | None] = mapped_column(Text)

    machine: Mapped['Machine'] = relationship('Machine', back_populates='energy_reading')
    shift: Mapped['Shift'] = relationship('Shift', back_populates='energy_reading')


class FaultEvent(Base):
    __tablename__ = 'fault_event'
    __table_args__ = (
        ForeignKeyConstraint(['machine_code'], ['machine.machine_code'], name='fault_event_machine_code_fkey'),
        ForeignKeyConstraint(['stop_reason_code'], ['stop_reason.stop_reason_code'], name='fault_event_stop_reason_code_fkey'),
        PrimaryKeyConstraint('fault_event_id', name='fault_event_pkey')
    )

    fault_event_id: Mapped[str] = mapped_column(Text, primary_key=True)
    machine_code: Mapped[str] = mapped_column(Text, nullable=False)
    fault_type: Mapped[str] = mapped_column(Text, nullable=False)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    component: Mapped[str | None] = mapped_column(Text)
    degradation_start_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    detected_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    projected_failure_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    outcome: Mapped[str | None] = mapped_column(Text)
    downtime_start_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    downtime_end_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    stop_reason_code: Mapped[str | None] = mapped_column(Text)
    work_order_id: Mapped[str | None] = mapped_column(Text)
    source_file: Mapped[str | None] = mapped_column(Text)

    machine: Mapped['Machine'] = relationship('Machine', back_populates='fault_event')
    stop_reason: Mapped[Optional['StopReason']] = relationship('StopReason', back_populates='fault_event')
    telemetry_reading: Mapped[list['TelemetryReading']] = relationship('TelemetryReading', back_populates='fault_event', lazy='raise')
    work_order: Mapped[Optional['WorkOrder']] = relationship('WorkOrder', uselist=False, back_populates='fault_event')
    defect: Mapped[list['Defect']] = relationship('Defect', back_populates='linked_fault_event', lazy='raise')


class ProductionOrder(Base):
    __tablename__ = 'production_order'
    __table_args__ = (
        ForeignKeyConstraint(['machine_code'], ['machine.machine_code'], name='production_order_machine_code_fkey'),
        PrimaryKeyConstraint('order_id', name='production_order_pkey'),
        Index('production_order_machine_code_idx', 'machine_code')
    )

    order_id: Mapped[str] = mapped_column(Text, primary_key=True)
    machine_code: Mapped[str] = mapped_column(Text, nullable=False)
    product_code: Mapped[str] = mapped_column(Text, nullable=False)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    customer_code: Mapped[str | None] = mapped_column(Text)
    insulation_colour: Mapped[str | None] = mapped_column(Text)
    planned_length_m: Mapped[int | None] = mapped_column(Integer)
    reel_length_m: Mapped[int | None] = mapped_column(Integer)
    n_reels: Mapped[int | None] = mapped_column(Integer)
    release_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    actual_start_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    actual_end_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    produced_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    good_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    scrap_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    rework_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    status: Mapped[str | None] = mapped_column(Text)
    source_file: Mapped[str | None] = mapped_column(Text)

    machine: Mapped['Machine'] = relationship('Machine', back_populates='production_order')
    machine_state: Mapped[list['MachineState']] = relationship('MachineState', back_populates='order', lazy='raise')
    telemetry_reading: Mapped[list['TelemetryReading']] = relationship('TelemetryReading', back_populates='order', lazy='raise')
    defect: Mapped[list['Defect']] = relationship('Defect', back_populates='order', lazy='raise')


class ShiftKpi(Base):
    __tablename__ = 'shift_kpi'
    __table_args__ = (
        ForeignKeyConstraint(['machine_code'], ['machine.machine_code'], name='shift_kpi_machine_code_fkey'),
        ForeignKeyConstraint(['shift_id'], ['shift.shift_id'], name='shift_kpi_shift_id_fkey'),
        PrimaryKeyConstraint('shift_id', 'machine_code', name='shift_kpi_pkey')
    )

    shift_id: Mapped[str] = mapped_column(Text, primary_key=True)
    machine_code: Mapped[str] = mapped_column(Text, primary_key=True)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    crew_id: Mapped[str | None] = mapped_column(Text)
    produced_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    good_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    scrap_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    rework_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    ideal_run_time_min: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    actual_production_time_min: Mapped[int | None] = mapped_column(Integer)
    setup_time_min: Mapped[int | None] = mapped_column(Integer)
    planned_downtime_min: Mapped[int | None] = mapped_column(Integer)
    unplanned_downtime_min: Mapped[int | None] = mapped_column(Integer)
    not_scheduled_min: Mapped[int | None] = mapped_column(Integer)
    planned_busy_time_min: Mapped[int | None] = mapped_column(Integer)
    availability: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    performance: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    quality_rate: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    oee: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    source_file: Mapped[str | None] = mapped_column(Text)

    machine: Mapped['Machine'] = relationship('Machine', back_populates='shift_kpi')
    shift: Mapped['Shift'] = relationship('Shift', back_populates='shift_kpi')


class MachineState(Base):
    __tablename__ = 'machine_state'
    __table_args__ = (
        ForeignKeyConstraint(['machine_code'], ['machine.machine_code'], name='machine_state_machine_code_fkey'),
        ForeignKeyConstraint(['order_id'], ['production_order.order_id'], name='machine_state_order_id_fkey'),
        ForeignKeyConstraint(['shift_id'], ['shift.shift_id'], name='machine_state_shift_id_fkey'),
        ForeignKeyConstraint(['stop_reason_code'], ['stop_reason.stop_reason_code'], name='machine_state_stop_reason_code_fkey'),
        PrimaryKeyConstraint('state_event_id', name='machine_state_pkey'),
        Index('machine_state_machine_code_start_ts_utc_idx', 'machine_code', 'start_ts_utc'),
        Index('machine_state_order_id_idx', 'order_id'),
        Index('machine_state_shift_id_idx', 'shift_id')
    )

    state_event_id: Mapped[str] = mapped_column(Text, primary_key=True)
    machine_code: Mapped[str] = mapped_column(Text, nullable=False)
    shift_id: Mapped[str] = mapped_column(Text, nullable=False)
    start_ts_utc: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False)
    end_ts_utc: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False)
    duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    stop_reason_code: Mapped[str] = mapped_column(Text, nullable=False)
    order_id: Mapped[str] = mapped_column(Text, nullable=False)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    crew_id: Mapped[str | None] = mapped_column(Text)
    start_ts_local: Mapped[datetime.datetime | None] = mapped_column(DateTime)
    product_code: Mapped[str | None] = mapped_column(Text)
    produced_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    good_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    scrap_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    rework_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    ideal_run_time_min: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    source_file: Mapped[str | None] = mapped_column(Text)

    machine: Mapped['Machine'] = relationship('Machine', back_populates='machine_state')
    order: Mapped['ProductionOrder'] = relationship('ProductionOrder', back_populates='machine_state')
    shift: Mapped['Shift'] = relationship('Shift', back_populates='machine_state')
    stop_reason: Mapped['StopReason'] = relationship('StopReason', back_populates='machine_state')


class TelemetryReading(Base):
    __tablename__ = 'telemetry_reading'
    __table_args__ = (
        CheckConstraint("resolution = ANY (ARRAY['1min'::text, '5s'::text])", name='telemetry_reading_resolution_check'),
        ForeignKeyConstraint(['fault_event_id'], ['fault_event.fault_event_id'], name='telemetry_reading_fault_event_id_fkey'),
        ForeignKeyConstraint(['machine_code'], ['machine.machine_code'], name='telemetry_reading_machine_code_fkey'),
        ForeignKeyConstraint(['order_id'], ['production_order.order_id'], name='telemetry_reading_order_id_fkey'),
        ForeignKeyConstraint(['shift_id'], ['shift.shift_id'], name='telemetry_reading_shift_id_fkey'),
        ForeignKeyConstraint(['stop_reason_code'], ['stop_reason.stop_reason_code'], name='telemetry_reading_stop_reason_code_fkey'),
        PrimaryKeyConstraint('machine_code', 'ts_utc', 'resolution', name='telemetry_reading_pkey')
    )

    ts_utc: Mapped[datetime.datetime] = mapped_column(DateTime(True), primary_key=True)
    machine_code: Mapped[str] = mapped_column(Text, primary_key=True)
    resolution: Mapped[str] = mapped_column(Text, primary_key=True)
    shift_id: Mapped[str] = mapped_column(Text, nullable=False)
    stop_reason_code: Mapped[str] = mapped_column(Text, nullable=False)
    order_id: Mapped[str] = mapped_column(Text, nullable=False)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    state: Mapped[str | None] = mapped_column(Text)
    product_code: Mapped[str | None] = mapped_column(Text)
    line_speed_m_min: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    screw_speed_rpm: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    motor_current_a: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    melt_pressure_bar: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    melt_temp_c: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    barrel_temp_z1_c: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    barrel_temp_z2_c: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    barrel_temp_z3_c: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    barrel_temp_z4_c: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    barrel_temp_z5_c: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    vibration_rms_mm_s: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    gearbox_oil_temp_c: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    cooling_water_temp_c: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    outer_diameter_mm: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    eccentricity_pct: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    spark_faults_count: Mapped[int | None] = mapped_column(Integer)
    power_kw: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    ambient_temp_c: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    fault_event_id: Mapped[str | None] = mapped_column(Text)
    fault_type: Mapped[str | None] = mapped_column(Text)
    health_index: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    rul_min: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    degradation_phase: Mapped[str | None] = mapped_column(Text)
    source_file: Mapped[str | None] = mapped_column(Text)

    fault_event: Mapped[Optional['FaultEvent']] = relationship('FaultEvent', back_populates='telemetry_reading')
    machine: Mapped['Machine'] = relationship('Machine', back_populates='telemetry_reading')
    order: Mapped['ProductionOrder'] = relationship('ProductionOrder', back_populates='telemetry_reading')
    shift: Mapped['Shift'] = relationship('Shift', back_populates='telemetry_reading')
    stop_reason: Mapped['StopReason'] = relationship('StopReason', back_populates='telemetry_reading')


class WorkOrder(Base):
    __tablename__ = 'work_order'
    __table_args__ = (
        ForeignKeyConstraint(['fault_event_id'], ['fault_event.fault_event_id'], name='work_order_fault_event_id_fkey'),
        ForeignKeyConstraint(['machine_code'], ['machine.machine_code'], name='work_order_machine_code_fkey'),
        ForeignKeyConstraint(['stop_reason_code'], ['stop_reason.stop_reason_code'], name='work_order_stop_reason_code_fkey'),
        PrimaryKeyConstraint('wo_id', name='work_order_pkey'),
        UniqueConstraint('fault_event_id', name='work_order_fault_event_id_key')
    )

    wo_id: Mapped[str] = mapped_column(Text, primary_key=True)
    machine_code: Mapped[str] = mapped_column(Text, nullable=False)
    wo_type: Mapped[str] = mapped_column(Text, nullable=False)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    priority: Mapped[str | None] = mapped_column(Text)
    fault_event_id: Mapped[str | None] = mapped_column(Text)
    component: Mapped[str | None] = mapped_column(Text)
    failure_mode: Mapped[str | None] = mapped_column(Text)
    reported_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    start_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    end_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    downtime_min: Mapped[int | None] = mapped_column(Integer)
    stop_reason_code: Mapped[str | None] = mapped_column(Text)
    technician_ids: Mapped[str | None] = mapped_column(Text)
    labor_hours: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    spare_parts: Mapped[str | None] = mapped_column(Text)
    parts_cost_egp: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    labor_cost_egp: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    total_cost_egp: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    trigger: Mapped[str | None] = mapped_column(Text)
    findings: Mapped[str | None] = mapped_column(Text)
    action_taken: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(Text)
    source_file: Mapped[str | None] = mapped_column(Text)

    fault_event: Mapped[Optional['FaultEvent']] = relationship('FaultEvent', back_populates='work_order')
    machine: Mapped['Machine'] = relationship('Machine', back_populates='work_order')
    stop_reason: Mapped[Optional['StopReason']] = relationship('StopReason', back_populates='work_order')
    defect: Mapped[list['Defect']] = relationship('Defect', back_populates='linked_work_order', lazy='raise')


class Defect(Base):
    __tablename__ = 'defect'
    __table_args__ = (
        ForeignKeyConstraint(['linked_fault_event_id'], ['fault_event.fault_event_id'], name='defect_linked_fault_event_id_fkey'),
        ForeignKeyConstraint(['linked_work_order_id'], ['work_order.wo_id'], name='defect_linked_work_order_id_fkey'),
        ForeignKeyConstraint(['machine_code'], ['machine.machine_code'], name='defect_machine_code_fkey'),
        ForeignKeyConstraint(['order_id'], ['production_order.order_id'], name='defect_order_id_fkey'),
        ForeignKeyConstraint(['shift_id'], ['shift.shift_id'], name='defect_shift_id_fkey'),
        PrimaryKeyConstraint('incident_id', name='defect_pkey'),
        Index('defect_machine_code_detected_ts_utc_idx', 'machine_code', 'detected_ts_utc'),
        Index('defect_order_id_idx', 'order_id')
    )

    incident_id: Mapped[str] = mapped_column(Text, primary_key=True)
    machine_code: Mapped[str] = mapped_column(Text, nullable=False)
    shift_id: Mapped[str] = mapped_column(Text, nullable=False)
    detected_ts_utc: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False)
    defect_code: Mapped[str] = mapped_column(Text, nullable=False)
    order_id: Mapped[str] = mapped_column(Text, nullable=False)
    loaded_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('now()'))
    start_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    end_ts_utc: Mapped[datetime.datetime | None] = mapped_column(DateTime(True))
    crew_id: Mapped[str | None] = mapped_column(Text)
    duration_min: Mapped[int | None] = mapped_column(Integer)
    defect_family_id: Mapped[str | None] = mapped_column(Text)
    defect_family: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str | None] = mapped_column(Text)
    detection_method: Mapped[str | None] = mapped_column(Text)
    product_code: Mapped[str | None] = mapped_column(Text)
    reel_position_start_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    affected_length_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    qc_decision: Mapped[str | None] = mapped_column(Text)
    scrap_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    rework_m: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    cost_egp: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    root_cause_category: Mapped[str | None] = mapped_column(Text)
    root_cause_detail: Mapped[str | None] = mapped_column(Text)
    cause_source: Mapped[str | None] = mapped_column(Text)
    linked_fault_event_id: Mapped[str | None] = mapped_column(Text)
    health_index_at_detection: Mapped[decimal.Decimal | None] = mapped_column(Numeric)
    corrective_action: Mapped[str | None] = mapped_column(Text)
    verified_by: Mapped[str | None] = mapped_column(Text)
    linked_work_order_id: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(Text)
    source_file: Mapped[str | None] = mapped_column(Text)

    linked_fault_event: Mapped[Optional['FaultEvent']] = relationship('FaultEvent', back_populates='defect')
    linked_work_order: Mapped[Optional['WorkOrder']] = relationship('WorkOrder', back_populates='defect')
    machine: Mapped['Machine'] = relationship('Machine', back_populates='defect')
    order: Mapped['ProductionOrder'] = relationship('ProductionOrder', back_populates='defect')
    shift: Mapped['Shift'] = relationship('Shift', back_populates='defect')


class AppUser(Base):
    """A login account. Hashing, roles and permissions live in the auth service (B1)."""

    __tablename__ = 'users'
    __table_args__ = (
        CheckConstraint("role = ANY (ARRAY['operator'::text, 'engineer'::text, 'management'::text, "
                        "'admin'::text])", name='users_role_check'),
        CheckConstraint('username = lower(username) AND length(username) > 0', name='users_username_check'),
        PrimaryKeyConstraint('username', name='users_pkey'),
    )

    username: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('true'))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False,
                                                          server_default=text('now()'))
