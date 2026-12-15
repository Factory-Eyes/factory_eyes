"""Keycloak tokens: good ones are accepted, every kind of bad one gets 401."""
import base64
import json
import threading
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from fastapi.testclient import TestClient

from app.main import create_app
from app.security import TokenVerifier

from .conftest import (
    ATTACKER_KEY,
    AUDIENCE,
    ISSUER,
    KEYCLOAK_KEY,
    KID,
    bearer,
    make_token,
)

ME = "/api/v1/auth/me"

# ---------- good tokens ----------

@pytest.mark.parametrize("username,role,name", [
    ("operator1", "operator", "Operator One"),
    ("engineer1", "engineer", "Engineer One"),
    ("manager1", "management", "Manager One"),
    ("admin1", "admin", "Admin One"),
])
def test_valid_keycloak_token_accepted(client, username, role, name):
    r = client.get(ME, headers=bearer(make_token(username)))
    assert r.status_code == 200
    assert r.json() == {"username": username, "name": name, "role": role}


def test_strongest_role_wins_if_user_has_two(client):
    r = client.get(ME, headers=bearer(make_token("someone", roles=["operator", "admin"])))
    assert r.json()["role"] == "admin"


def test_no_factory_eyes_role_gets_403(client):
    r = client.get(ME, headers=bearer(make_token("someone", roles=[])))
    assert r.status_code == 403
    assert r.json() == {"detail": "Your account has no Factory Eyes role"}


# ---------- bad tokens: all 401 ----------

def _forge_payload(token: str, **changes) -> str:
    h, p, s = token.split(".")
    claims = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    claims.update(changes)
    p2 = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    return f"{h}.{p2}.{s}"


def test_no_token(client):
    r = client.get(ME)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_garbage_token(client):
    assert client.get(ME, headers=bearer("not-a-jwt")).status_code == 401


def test_edited_token_rejected(client):
    """An operator who edits the roles inside their token to admin gets 401, never admin."""
    forged = _forge_payload(make_token("operator1"), realm_access={"roles": ["admin"]})
    assert client.get(ME, headers=bearer(forged)).status_code == 401


def test_token_signed_by_someone_else_rejected(client):
    assert client.get(ME, headers=bearer(make_token("admin1", key=ATTACKER_KEY))).status_code == 401


def test_alg_none_rejected(client):
    claims = jwt.decode(make_token("admin1"), options={"verify_signature": False})
    unsigned = jwt.encode(claims, None, algorithm="none")
    assert client.get(ME, headers=bearer(unsigned)).status_code == 401


def test_hs256_signed_with_public_key_rejected(client):
    """Classic trick: sign with HS256 using the public key as the 'secret'. Pinned RS256 blocks it."""
    public_pem = KEYCLOAK_KEY.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    claims = jwt.decode(make_token("admin1"), options={"verify_signature": False})
    header = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()).rstrip(b"=")
    body = base64.urlsafe_b64encode(json.dumps(claims, default=str).encode()).rstrip(b"=")
    import hashlib
    import hmac
    sig = base64.urlsafe_b64encode(hmac.new(public_pem, header + b"." + body, hashlib.sha256).digest()).rstrip(b"=")
    token = b".".join([header, body, sig]).decode()
    assert client.get(ME, headers=bearer(token)).status_code == 401


def test_expired_token_rejected(client):
    old = datetime.now(UTC) - timedelta(hours=1)
    assert client.get(ME, headers=bearer(make_token(now=old))).status_code == 401


def test_wrong_issuer_rejected(client):
    """A token from another Keycloak realm (or another Keycloak) is refused."""
    token = make_token(iss="http://localhost:8081/realms/master")
    assert client.get(ME, headers=bearer(token)).status_code == 401


def test_wrong_audience_rejected(client):
    """A token made for another app is refused."""
    assert client.get(ME, headers=bearer(make_token(aud="some-other-app"))).status_code == 401


def test_id_token_rejected(client):
    """Only access tokens open the API, not ID tokens or refresh tokens."""
    assert client.get(ME, headers=bearer(make_token(typ="ID"))).status_code == 401
    assert client.get(ME, headers=bearer(make_token(typ="Refresh"))).status_code == 401


def test_basic_auth_scheme_rejected(client):
    assert client.get(ME, headers={"Authorization": "Basic YWRtaW46YWRtaW4="}).status_code == 401


def test_old_login_route_is_gone(client):
    """Passwords now go only to Keycloak; this service has no login route."""
    r = client.post("/api/v1/auth/login", json={"username": "admin1", "password": "x"})
    assert r.status_code in (404, 405)


# ---------- the real key download path (JWKS), with a tiny fake Keycloak ----------

def _jwks() -> dict:
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEYCLOAK_KEY.public_key()))
    jwk.update({"kid": KID, "use": "sig", "alg": "RS256"})
    return {"keys": [jwk]}


@pytest.fixture
def fake_keycloak():
    body = json.dumps(_jwks()).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/realms/factory-eyes/protocol/openid-connect/certs"
    server.shutdown()


def test_public_keys_downloaded_from_jwks(fake_keycloak, settings):
    from dataclasses import replace
    app = create_app(TokenVerifier(replace(settings, jwks_url=fake_keycloak)))
    client = TestClient(app)
    assert client.get(ME, headers=bearer(make_token("engineer1"))).status_code == 200
    assert client.get(ME, headers=bearer(make_token("engineer1", key=ATTACKER_KEY))).status_code == 401


def test_keycloak_down_gives_503_not_401(settings):
    from dataclasses import replace
    down = replace(settings, jwks_url="http://127.0.0.1:9/realms/factory-eyes/protocol/openid-connect/certs")
    client = TestClient(create_app(TokenVerifier(down)))
    r = client.get(ME, headers=bearer(make_token("engineer1")))
    assert r.status_code == 503


def test_settings_from_env(settings):
    assert settings.issuer == ISSUER
    assert settings.audience == AUDIENCE
    assert settings.jwks_url == ISSUER + "/protocol/openid-connect/certs"


def test_missing_issuer_fails_fast(monkeypatch):
    from app.config import get_settings
    monkeypatch.delenv("OIDC_ISSUER")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError):
        get_settings()
    get_settings.cache_clear()
