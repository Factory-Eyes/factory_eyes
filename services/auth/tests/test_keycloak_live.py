"""Optional check against a REAL running Keycloak (skipped unless KEYCLOAK_TEST_URL is set).

    $env:KEYCLOAK_TEST_URL = "http://localhost:8081"
    pytest tests/test_keycloak_live.py -v

Uses the dev-only client factory-eyes-dev to get a token with a username and password.
"""
import json
import os
import urllib.parse
import urllib.request
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.security import TokenVerifier

from .conftest import bearer

KEYCLOAK = os.environ.get("KEYCLOAK_TEST_URL", "").rstrip("/")
PASSWORD = os.environ.get("KEYCLOAK_TEST_PASSWORD", "FactoryEyes-Demo-1")
pytestmark = pytest.mark.skipif(not KEYCLOAK, reason="KEYCLOAK_TEST_URL not set")


def keycloak_token(username: str) -> str:
    data = urllib.parse.urlencode({"grant_type": "password", "client_id": "factory-eyes-dev",
                                   "username": username, "password": PASSWORD}).encode()
    url = f"{KEYCLOAK}/realms/factory-eyes/protocol/openid-connect/token"
    with urllib.request.urlopen(url, data=data, timeout=10) as r:
        return json.load(r)["access_token"]


@pytest.fixture
def live_client(settings):
    issuer = f"{KEYCLOAK}/realms/factory-eyes"
    live = replace(settings, issuer=issuer, jwks_url=f"{issuer}/protocol/openid-connect/certs")
    return TestClient(create_app(TokenVerifier(live)))


@pytest.mark.parametrize("username,role", [
    ("operator1", "operator"), ("engineer1", "engineer"),
    ("manager1", "management"), ("admin1", "admin"),
])
def test_real_keycloak_token(live_client, username, role):
    r = live_client.get("/api/v1/auth/me", headers=bearer(keycloak_token(username)))
    assert r.status_code == 200
    assert r.json()["username"] == username
    assert r.json()["role"] == role


def test_real_keycloak_unknown_user_gets_no_token():
    """Uses a made-up user so repeated runs never trip brute-force lockout on a real demo user."""
    with pytest.raises(urllib.error.HTTPError) as err:
        data = urllib.parse.urlencode({"grant_type": "password", "client_id": "factory-eyes-dev",
                                       "username": "no-such-user", "password": "wrong-password"}).encode()
        urllib.request.urlopen(f"{KEYCLOAK}/realms/factory-eyes/protocol/openid-connect/token", data=data)
    assert err.value.code == 400  # Keycloak answers invalid_grant
    assert json.load(err.value)["error"] == "invalid_grant"
