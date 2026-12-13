# Factory Eyes: B2 database kit (schema v3, no D8)

Builds the 11 tables of ERD v3 on Sama's database and loads the ElSewedy CSVs.
Tested on PostgreSQL 16: migration up/down/up passes, full load = 1,624,452 telemetry rows
plus all D4–D7 rows, and a second load adds 0 rows.

## What Sama's setup gives you
A running database container (TimescaleDB / Postgres + pgvector) plus Kafka and MinIO.
You only need the database part for B2. The local TimescaleDB compose file from the earlier
B2 kit is no longer needed; use Sama's instead.

Ask Sama one thing first: are Timescale and Postgres+pgvector **one database or two**?
Put all 11 tables in **one** database (the TimescaleDB one): foreign keys cannot cross servers.

## Steps
1. **Get the repo.** Clone the team monorepo and make a branch: `git checkout -b feat/data-schema`.
   Copy this kit's files into it (e.g. `services/data/` or wherever Sama's layout puts data code).
2. **Credentials go in `.env`, never in git.**
   `cp .env.example .env`, then fill in Sama's values:
   `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME`
   and `ELSEWEDY_DATA_DIR=` the folder on your laptop holding the CSVs.
   `.gitignore` already excludes `.env` and `*.csv`. Run `git status` and make sure neither shows up.
   The ElSewedy CSVs stay outside the repo.
3. **Install.** `python -m venv .venv`, activate it, `pip install -r requirements.txt`.
4. **Check the connection.** `alembic current` should print nothing and no error.
   If it fails: host is `localhost` when you run on the same machine as Docker, or the
   compose service name only from inside another container. Check the port Sama exposed.
5. **Create the tables.** `alembic upgrade head`.
   Check: `\dt` in psql shows 11 tables. If TimescaleDB is installed, `SELECT hypertable_name FROM
   timescaledb_information.hypertables;` shows `telemetry_reading` and `energy_reading`.
6. **Load the data.** `python loaders/load_elsewedy.py` (about 1 minute; add `--skip-telemetry` for a quick first try).
   It prints rows per file and final counts. Expected counts:
   stop_reason 17 · machine 4 · shift 549 · production_order 1,422 · shift_kpi 2,196 ·
   machine_state 18,564 · fault_event 48 · work_order 170 · defect 5,878 · energy_reading 70,256 ·
   telemetry_reading 1,624,452.
7. **Prove it's re-runnable.** Run step 6 again: every file should report `new 0`.
8. **Test.** On an EMPTY test database only (the test drops tables):
   `TEST_DATABASE_URL=... pytest -q`.
9. **Pull request.** Commit the migration, loader, tests and README (no `.env`, no CSVs), open a PR,
   ask Sama to review. This closes B2's week-one "migrations running in compose" task.

## When data changes later
- **Schema changes** (new column, or the real D8): add a new Alembic migration
  (`alembic revision -m "add cost tables"`), never edit 0001 after it's merged.
- **More ElSewedy rows:** drop the new CSVs in the data folder and re-run the loader.
  Existing rows are skipped by primary key, new ones are added.
- **Real D8:** comes as a new migration plus a new loader step. Nothing in v3 depends on it.

## Next (week two)
The `factory_data` data-access library for B1 and F, due Dec 26, reads from these tables.
