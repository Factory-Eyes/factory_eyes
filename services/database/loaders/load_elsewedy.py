"""Load the ElSewedy CSVs into the Factory Eyes database. Safe to re-run.

Each file is COPYed into a temporary staging table, then inserted with
ON CONFLICT DO NOTHING on the table's primary key: rows already loaded are skipped,
new rows (e.g. more months from ElSewedy) are added. Foreign keys are enforced,
so files load in dependency order and a bad ID stops the load with a clear error.

Usage (from the b2-database folder, with .env filled in):
  python loaders/load_elsewedy.py                 # everything
  python loaders/load_elsewedy.py --skip-telemetry
  python loaders/load_elsewedy.py --only defect work_order
"""
import argparse
import glob
import os
import pathlib
import sys
import time

import psycopg
from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

# (table, file pattern) in foreign-key order. machine and shift are derived from D4_shift_counts.
PLAN = [
    ("stop_reason", "D4_stop_reasons.csv"),
    ("machine", "D4_shift_counts.csv"),
    ("shift", "D4_shift_counts.csv"),
    ("production_order", "D4_production_orders.csv"),
    ("shift_kpi", "D4_shift_counts.csv"),
    ("machine_state", "D4_machine_states_counts.csv"),
    ("fault_event", "D6_fault_events.csv"),
    ("work_order", "D6_maintenance_work_orders.csv"),
    ("defect", "D5_defect_register.csv"),
    ("energy_reading", "D7_energy_15min.csv"),
    ("telemetry_reading", "D3_machine_telemetry_*_EXT_ELSW_*.csv"),
]
DERIVED = {  # tables built from another table's staging data
    "machine": "(machine_code, source_file) SELECT DISTINCT machine_code, %(src)s FROM stg",
    "shift": "(shift_id, shift_code, shift_start_ts_utc, shift_length_min, source_file) "
             "SELECT DISTINCT shift_id, shift_code, shift_start_ts_utc, shift_length_min, %(src)s FROM stg",
}


def header(path):
    with open(path, newline="") as f:
        return f.readline().strip().split(",")


def copy_into_staging(cur, path, stg_cols, like_table):
    cur.execute(f"CREATE TEMP TABLE stg (LIKE {like_table} INCLUDING DEFAULTS) ON COMMIT DROP")
    cur.execute(f"ALTER TABLE stg ALTER COLUMN source_file SET DEFAULT '{path.name}'")
    if like_table == "telemetry_reading":
        res = "5s" if "_5s_" in path.name else "1min"
        cur.execute(f"ALTER TABLE stg ALTER COLUMN resolution SET DEFAULT '{res}'")
    cols = ", ".join(stg_cols)
    with open(path, "rb") as f, cur.copy(f"COPY stg ({cols}) FROM STDIN (FORMAT csv, HEADER true)") as cp:
        while chunk := f.read(1 << 20):
            cp.write(chunk)


def load(conn, table, path):
    cols = header(path)
    t0 = time.time()
    with conn.transaction(), conn.cursor() as cur:
        if table in DERIVED:
            cur.execute("CREATE TEMP TABLE stg_raw (LIKE shift_kpi INCLUDING DEFAULTS) ON COMMIT DROP")
            cur.execute("ALTER TABLE stg_raw ADD COLUMN shift_code TEXT, ADD COLUMN shift_start_ts_utc TIMESTAMPTZ, "
                        "ADD COLUMN shift_length_min INTEGER")
            with open(path, "rb") as f, cur.copy(f"COPY stg_raw ({', '.join(cols)}) FROM STDIN (FORMAT csv, HEADER true)") as cp:
                while chunk := f.read(1 << 20):
                    cp.write(chunk)
            cur.execute("ALTER TABLE stg_raw RENAME TO stg")
            cur.execute(f"INSERT INTO {table} {DERIVED[table]} ON CONFLICT DO NOTHING", {"src": path.name})
        elif table == "shift_kpi":
            cur.execute("CREATE TEMP TABLE stg (LIKE shift_kpi INCLUDING DEFAULTS) ON COMMIT DROP")
            cur.execute(f"ALTER TABLE stg ALTER COLUMN source_file SET DEFAULT '{path.name}'")
            cur.execute("ALTER TABLE stg ADD COLUMN shift_code TEXT, ADD COLUMN shift_start_ts_utc TIMESTAMPTZ, "
                        "ADD COLUMN shift_length_min INTEGER")
            with open(path, "rb") as f, cur.copy(f"COPY stg ({', '.join(cols)}) FROM STDIN (FORMAT csv, HEADER true)") as cp:
                while chunk := f.read(1 << 20):
                    cp.write(chunk)
            cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'shift_kpi' ORDER BY ordinal_position")
            tcols = ", ".join(r[0] for r in cur.fetchall())
            cur.execute(f"INSERT INTO shift_kpi ({tcols}) SELECT {tcols} FROM stg ON CONFLICT DO NOTHING")
        else:
            copy_into_staging(cur, path, cols, table)
            cur.execute(f"INSERT INTO {table} SELECT * FROM stg ON CONFLICT DO NOTHING")
        added = cur.rowcount
        cur.execute("SELECT count(*) FROM stg")
        in_file = cur.fetchone()[0]
    print(f"  {table:<18} {path.name:<45} file rows {in_file:>9,}  new {added:>9,}  ({time.time() - t0:.1f}s)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.environ.get("ELSEWEDY_DATA_DIR"), help="folder with the CSVs")
    ap.add_argument("--only", nargs="*", help="load only these tables")
    ap.add_argument("--skip-telemetry", action="store_true")
    a = ap.parse_args()
    if not a.data:
        sys.exit("Set ELSEWEDY_DATA_DIR in .env or pass --data")
    url = os.environ.get("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://")
    if not url:
        sys.exit("DATABASE_URL is not set (.env)")
    data = pathlib.Path(a.data).expanduser()
    with psycopg.connect(url) as conn:
        for table, pattern in PLAN:
            if a.only and table not in a.only:
                continue
            if a.skip_telemetry and table == "telemetry_reading":
                continue
            files = sorted(pathlib.Path(p) for p in glob.glob(str(data / pattern)))
            if not files:
                sys.exit(f"No file matching {pattern} in {data}")
            for path in files:
                load(conn, table, path)
        print("\nrow counts:")
        with conn.cursor() as cur:
            for table, _ in PLAN:
                cur.execute(f"SELECT count(*) FROM {table}")
                print(f"  {table:<18} {cur.fetchone()[0]:>10,}")


if __name__ == "__main__":
    main()
