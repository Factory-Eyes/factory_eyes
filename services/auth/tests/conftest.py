import os

# Test-only values, set before the app is imported. Never use these outside tests.
os.environ["JWT_SECRET"] = "test-secret-only-for-pytest-0123456789-abcdefghij"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
os.environ.pop("AUTH_DEMO_PASSWORD", None)

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app
from app.roles import Role
from app.users import UserStore

PASSWORD = "Correct-Horse-42"


@pytest.fixture
def settings():
    get_settings.cache_clear()
    return get_settings()


@pytest.fixture
def client(settings):
    store = UserStore()
    store.add("operator1", PASSWORD, Role.OPERATOR)
    store.add("engineer1", PASSWORD, Role.ENGINEER)
    store.add("manager1", PASSWORD, Role.MANAGEMENT)
    store.add("admin1", PASSWORD, Role.ADMIN)
    store.add("disabled1", PASSWORD, Role.OPERATOR, active=False)
    return TestClient(create_app(store))


def login(client, username="operator1", password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}
