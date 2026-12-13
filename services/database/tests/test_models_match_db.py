"""The Python classes in factory_data.models must match the tables the migrations build."""
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine

from factory_data.models import Base


def _skip_db_only_indexes(obj, name, type_, reflected, compare_to):
    # TimescaleDB adds its own time index to hypertables; that's not a drift.
    return not (type_ == "index" and reflected and compare_to is None)


def test_models_match_migrations(migrated, test_url):
    with create_engine(test_url).connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"include_object": _skip_db_only_indexes,
                                                     "compare_type": True})
        diff = [d for d in compare_metadata(ctx, Base.metadata)
                if not (isinstance(d, tuple) and d[0] == "remove_table" and d[1].name == "alembic_version")]
    assert diff == []
