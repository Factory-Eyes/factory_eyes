"""Users stored in the real database (B2's users table) instead of memory.

These tests need an EMPTY test database and B2's factory_data installed:
    pip install -e ../database
    set TEST_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5433/factory_eyes_test
They are skipped when TEST_DATABASE_URL is not set, so CI and other laptops still pass.
"""
import os

import pytest

TEST_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set")


@pytest.fixture
def db_store():
    factory_data = pytest.importorskip("factory_data")
    from factory_data.models import AppUser
    from sqlalchemy import text

    from app.users import DbUserStore

    engine = factory_data.get_engine(TEST_URL)
    AppUser.__table__.create(engine, checkfirst=True)   # same table as B2's migration 0003
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE users"))
    return DbUserStore(TEST_URL)


def test_add_get_list_in_database(db_store):
    from app.roles import Role
    from app.security import verify_password

    db_store.add("Engineer2", "Long-Enough-Pass-1", Role.ENGINEER, name="Engineer Two")
    user = db_store.get("ENGINEER2")                       # case-insensitive
    assert user.username == "engineer2" and user.name == "Engineer Two"
    assert user.role is Role.ENGINEER and user.active
    assert user.password_hash.startswith("$2b$")           # only the hash is stored
    assert verify_password("Long-Enough-Pass-1", user.password_hash)
    assert [u.username for u in db_store.list_all()] == ["engineer2"]
    assert db_store.get("nobody") is None


def test_seed_is_safe_to_run_twice(db_store):
    from app.users import seed_demo_users

    created, skipped = seed_demo_users(db_store, "Demo-Pass-123")
    assert sorted(created) == ["admin1", "engineer1", "manager1", "operator1"] and skipped == []
    created, skipped = seed_demo_users(db_store, "Demo-Pass-123")
    assert created == [] and len(skipped) == 4


def test_login_against_database(db_store):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.users import seed_demo_users

    seed_demo_users(db_store, "Demo-Pass-123")
    client = TestClient(create_app(db_store))
    r = client.post("/api/v1/auth/login", json={"username": "admin1", "password": "Demo-Pass-123"})
    assert r.status_code == 200
    assert r.json()["user"] == {"username": "admin1", "name": "Admin One", "role": "admin"}
    wrong = client.post("/api/v1/auth/login", json={"username": "admin1", "password": "nope-nope"})
    assert wrong.status_code == 401

    # admin creates a user over the API, and it is really in the database
    token = r.json()["access_token"]
    r = client.post("/api/v1/auth/users", headers={"Authorization": f"Bearer {token}"},
                    json={"username": "kenzy", "name": "Kenzy", "password": "Long-Enough-Pass-1",
                          "role": "management"})
    assert r.status_code == 201
    assert db_store.get("kenzy").role.value == "management"
