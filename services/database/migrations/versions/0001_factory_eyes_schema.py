"""Factory Eyes schema v3: matches erd/factory_eyes_logical_erd_v3.drawio.

Every table and column name is the ElSewedy CSV header. Keys are ElSewedy's own IDs.
The only added column is telemetry_reading.resolution ('1min' or '5s', taken from the file name).
D8 cost parameters are left out until the real file arrives (add them in a later migration).

Revision ID: 0001_schema_v3
Revises:
Create Date: 2026-12-13
"""
from alembic import op

revision = "0001_schema_v3"
down_revision = None
branch_labels = None
depends_on = None

UPGRADE = """
-- ---------- core / shared ----------
CREATE TABLE machine (
    machine_code TEXT PRIMARY KEY
);

CREATE TABLE shift (
    shift_id           TEXT PRIMARY KEY,
    shift_code         TEXT NOT NULL,
    shift_start_ts_utc TIMESTAMPTZ NOT NULL,
    shift_length_min   INTEGER NOT NULL
);

CREATE TABLE stop_reason (
    stop_reason_code TEXT PRIMARY KEY,
    description      TEXT NOT NULL,
    state            TEXT NOT NULL,
    loss_category    TEXT,
    heaters_on       BOOLEAN NOT NULL
);

CREATE TABLE production_order (
    order_id            TEXT PRIMARY KEY,
    machine_code        TEXT NOT NULL REFERENCES machine,
    product_code        TEXT NOT NULL,
    customer_code       TEXT,
    insulation_colour   TEXT,
    planned_length_m    INTEGER,
    reel_length_m       INTEGER,
    n_reels             INTEGER,
    release_ts_utc      TIMESTAMPTZ,
    actual_start_ts_utc TIMESTAMPTZ,
    actual_end_ts_utc   TIMESTAMPTZ,
    produced_m          NUMERIC,
    good_m              NUMERIC,
    scrap_m             NUMERIC,
    rework_m            NUMERIC,
    status              TEXT
);
CREATE INDEX ON production_order (machine_code);

-- ---------- production (D4) ----------
CREATE TABLE machine_state (
    state_event_id     TEXT PRIMARY KEY,
    machine_code       TEXT NOT NULL REFERENCES machine,
    shift_id           TEXT NOT NULL REFERENCES shift,
    crew_id            TEXT,
    start_ts_utc       TIMESTAMPTZ NOT NULL,
    end_ts_utc         TIMESTAMPTZ NOT NULL,
    start_ts_local     TIMESTAMP,
    duration_min       INTEGER NOT NULL,
    state              TEXT NOT NULL,
    stop_reason_code   TEXT NOT NULL REFERENCES stop_reason,
    order_id           TEXT NOT NULL REFERENCES production_order,
    product_code       TEXT,
    produced_m         NUMERIC,
    good_m             NUMERIC,
    scrap_m            NUMERIC,
    rework_m           NUMERIC,
    ideal_run_time_min NUMERIC
);
CREATE INDEX ON machine_state (machine_code, start_ts_utc);
CREATE INDEX ON machine_state (shift_id);
CREATE INDEX ON machine_state (order_id);

CREATE TABLE shift_kpi (
    shift_id                   TEXT NOT NULL REFERENCES shift,
    machine_code               TEXT NOT NULL REFERENCES machine,
    crew_id                    TEXT,
    produced_m                 NUMERIC,
    good_m                     NUMERIC,
    scrap_m                    NUMERIC,
    rework_m                   NUMERIC,
    ideal_run_time_min         NUMERIC,
    actual_production_time_min INTEGER,
    setup_time_min             INTEGER,
    planned_downtime_min       INTEGER,
    unplanned_downtime_min     INTEGER,
    not_scheduled_min          INTEGER,
    planned_busy_time_min      INTEGER,
    availability               NUMERIC,
    performance                NUMERIC,
    quality_rate               NUMERIC,
    oee                        NUMERIC,
    PRIMARY KEY (shift_id, machine_code)
);

-- ---------- maintenance (D6) ----------
CREATE TABLE fault_event (
    fault_event_id           TEXT PRIMARY KEY,
    machine_code             TEXT NOT NULL REFERENCES machine,
    fault_type               TEXT NOT NULL,
    component                TEXT,
    degradation_start_ts_utc TIMESTAMPTZ,
    detected_ts_utc          TIMESTAMPTZ,
    projected_failure_ts_utc TIMESTAMPTZ,
    outcome                  TEXT,
    downtime_start_ts_utc    TIMESTAMPTZ,
    downtime_end_ts_utc      TIMESTAMPTZ,
    stop_reason_code         TEXT REFERENCES stop_reason,
    work_order_id            TEXT          -- mirror of work_order.fault_event_id (not a second FK)
);

CREATE TABLE work_order (
    wo_id            TEXT PRIMARY KEY,
    machine_code     TEXT NOT NULL REFERENCES machine,
    wo_type          TEXT NOT NULL,
    priority         TEXT,
    fault_event_id   TEXT UNIQUE REFERENCES fault_event,   -- 0..1 : 0..1 (42 pairs)
    component        TEXT,
    failure_mode     TEXT,
    reported_ts_utc  TIMESTAMPTZ,
    start_ts_utc     TIMESTAMPTZ,
    end_ts_utc       TIMESTAMPTZ,
    downtime_min     INTEGER,
    stop_reason_code TEXT REFERENCES stop_reason,
    technician_ids   TEXT,
    labor_hours      NUMERIC,
    spare_parts      TEXT,
    parts_cost_egp   NUMERIC,
    labor_cost_egp   NUMERIC,
    total_cost_egp   NUMERIC,
    trigger          TEXT,
    findings         TEXT,
    action_taken     TEXT,
    status           TEXT
);

-- ---------- quality (D5) ----------
CREATE TABLE defect (
    incident_id               TEXT PRIMARY KEY,
    machine_code              TEXT NOT NULL REFERENCES machine,
    start_ts_utc              TIMESTAMPTZ,
    end_ts_utc                TIMESTAMPTZ,
    shift_id                  TEXT NOT NULL REFERENCES shift,
    crew_id                   TEXT,
    duration_min              INTEGER,
    detected_ts_utc           TIMESTAMPTZ NOT NULL,
    defect_code               TEXT NOT NULL,
    defect_family_id          TEXT,
    defect_family             TEXT,
    severity                  TEXT,
    detection_method          TEXT,
    order_id                  TEXT NOT NULL REFERENCES production_order,
    product_code              TEXT,
    reel_position_start_m     NUMERIC,
    affected_length_m         NUMERIC,
    qc_decision               TEXT,
    scrap_m                   NUMERIC,
    rework_m                  NUMERIC,
    cost_egp                  NUMERIC,
    root_cause_category       TEXT,
    root_cause_detail         TEXT,
    cause_source              TEXT,
    linked_fault_event_id     TEXT REFERENCES fault_event,
    health_index_at_detection NUMERIC,
    corrective_action         TEXT,
    verified_by               TEXT,
    linked_work_order_id      TEXT REFERENCES work_order,
    status                    TEXT
);
CREATE INDEX ON defect (machine_code, detected_ts_utc);
CREATE INDEX ON defect (order_id);

-- ---------- energy (D7) ----------
CREATE TABLE energy_reading (
    interval_start_ts_utc        TIMESTAMPTZ NOT NULL,
    machine_code                 TEXT NOT NULL REFERENCES machine,
    shift_id                     TEXT NOT NULL REFERENCES shift,
    extruder_kwh                 NUMERIC,   -- parent meter = heater_kwh + drive_and_aux_kwh
    heater_kwh                   NUMERIC,
    drive_and_aux_kwh            NUMERIC,
    chiller_kwh_allocated        NUMERIC,
    compressed_air_kwh_allocated NUMERIC,
    produced_m                   NUMERIC,
    running_min                  INTEGER,
    total_kwh                    NUMERIC,   -- extruder + chiller + compressed_air; never sum all five
    kwh_per_km                   NUMERIC,   -- NULL when produced_m = 0
    PRIMARY KEY (machine_code, interval_start_ts_utc)
);

-- ---------- telemetry (D3) ----------
CREATE TABLE telemetry_reading (
    ts_utc               TIMESTAMPTZ NOT NULL,
    machine_code         TEXT NOT NULL REFERENCES machine,
    resolution           TEXT NOT NULL CHECK (resolution IN ('1min', '5s')),
    shift_id             TEXT NOT NULL REFERENCES shift,
    state                TEXT,
    stop_reason_code     TEXT NOT NULL REFERENCES stop_reason,
    order_id             TEXT NOT NULL REFERENCES production_order,
    product_code         TEXT,
    line_speed_m_min     NUMERIC,
    screw_speed_rpm      NUMERIC,
    motor_current_a      NUMERIC,
    melt_pressure_bar    NUMERIC,
    melt_temp_c          NUMERIC,
    barrel_temp_z1_c     NUMERIC,
    barrel_temp_z2_c     NUMERIC,
    barrel_temp_z3_c     NUMERIC,
    barrel_temp_z4_c     NUMERIC,
    barrel_temp_z5_c     NUMERIC,
    vibration_rms_mm_s   NUMERIC,
    gearbox_oil_temp_c   NUMERIC,
    cooling_water_temp_c NUMERIC,
    outer_diameter_mm    NUMERIC,
    eccentricity_pct     NUMERIC,
    spark_faults_count   INTEGER,
    power_kw             NUMERIC,
    ambient_temp_c       NUMERIC,
    fault_event_id       TEXT REFERENCES fault_event,
    -- prediction targets (labels): stored, never used as model inputs
    fault_type           TEXT,
    health_index         NUMERIC,   -- 0 = healthy, 1 = failed
    rul_min              NUMERIC,
    degradation_phase    TEXT,
    PRIMARY KEY (machine_code, ts_utc, resolution)
);
"""

# Hypertables when the server has TimescaleDB (Sama's stack); plain Postgres still works.
HYPERTABLES = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'timescaledb') THEN
        CREATE EXTENSION IF NOT EXISTS timescaledb;
        PERFORM create_hypertable('telemetry_reading', 'ts_utc', chunk_time_interval => INTERVAL '7 days');
        PERFORM create_hypertable('energy_reading', 'interval_start_ts_utc', chunk_time_interval => INTERVAL '30 days');
    ELSE
        RAISE NOTICE 'timescaledb not available: telemetry_reading and energy_reading stay plain tables';
    END IF;
END $$;
"""

DOWNGRADE = """
DROP TABLE IF EXISTS telemetry_reading, energy_reading, defect, work_order, fault_event,
    shift_kpi, machine_state, production_order, stop_reason, shift, machine CASCADE;
"""


def upgrade() -> None:
    op.execute(UPGRADE)
    op.execute(HYPERTABLES)


def downgrade() -> None:
    op.execute(DOWNGRADE)
