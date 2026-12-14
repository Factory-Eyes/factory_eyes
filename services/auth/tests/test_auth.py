"""W2 done-when: login returns a signed JWT, invalid and expired tokens are rejected."""
import base64
import json
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.roles import Role
from app.security import create_access_token, hash_password, verify_password

from .conftest import PASSWORD, bearer, login


# ---------- password hashing ----------

def test_password_is_hashed_with_bcrypt_and_salted():
    h1, h2 = hash_password(PASSWORD), hash_password(PASSWORD)
    assert h1.startswith("$2b$") and PASSWORD not in h1
    assert h1 != h2                      # random salt each time
    assert verify_password(PASSWORD, h1)
    assert not verify_password("wrong", h1)


def test_password_longer_than_72_bytes_is_refused():
    with pytest.raises(ValueError):
        hash_password("x" * 73)


# ---------- login ----------

@pytest.mark.parametrize("username,role", [
    ("operator1", Role.OPERATOR),
    ("engineer1", Role.ENGINEER),
    ("manager1", Role.MANAGEMENT),
    ("admin1", Role.ADMIN),
])
def test_login_returns_signed_jwt_with_role(client, settings, username, role):
    r = login(client, username)
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == role.value
    assert body["user"]["username"] == username
    assert body["expires_in"] == 30 * 60

    token = body["access_token"]
    header = jwt.get_unverified_header(token)
    assert header["alg"] == "HS256"
    # Verifying with the secret proves the token is signed by this service.
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"],
                        audience=settings.jwt_audience, issuer=settings.jwt_issuer)
    assert claims["sub"] == username
    assert claims["role"] == role.value
    assert claims["exp"] - claims["iat"] == 30 * 60


def test_wrong_password_rejected(client):
    r = login(client, password="wrong-password")
    assert r.status_code == 401
    assert "access_token" not in r.json()


def test_unknown_user_gets_same_error_as_wrong_password(client):
    wrong_pw = login(client, password="wrong-password")
    no_user = login(client, username="nobody")
    assert no_user.status_code == wrong_pw.status_code == 401
    assert no_user.json() == wrong_pw.json()   # no username enumeration


def test_disabled_user_cannot_log_in(client):
    assert login(client, username="disabled1").status_code == 401


def test_empty_fields_rejected(client):
    r = client.post("/api/v1/auth/login", json={"username": "", "password": ""})
    assert r.status_code == 422


# ---------- token validation ----------

def test_valid_token_accepted(client):
    token = login(client).json()["access_token"]
    r = client.get("/api/v1/auth/me", headers=bearer(token))
    assert r.status_code == 200
    assert r.json() == {"username": "operator1", "name": "operator1", "role": "operator"}


def test_missing_token_rejected(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_garbage_token_rejected(client):
    r = client.get("/api/v1/auth/me", headers=bearer("not.a.jwt"))
    assert r.status_code == 401


def _b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


def test_tampered_token_rejected(client):
    """Change the role in the payload to admin but keep the old signature."""
    token = login(client).json()["access_token"]
    header, payload, signature = token.split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    claims["role"] = "admin"
    forged = f"{header}.{_b64(claims)}.{signature}"
    assert client.get("/api/v1/auth/me", headers=bearer(forged)).status_code == 401


def test_token_signed_with_other_secret_rejected(client, settings):
    now = datetime.now(timezone.utc)
    forged = jwt.encode({"sub": "admin1", "role": "admin", "iss": settings.jwt_issuer,
                         "aud": settings.jwt_audience, "iat": now, "exp": now + timedelta(minutes=5)},
                        "attacker-secret-attacker-secret-attacker", algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers=bearer(forged)).status_code == 401


def test_alg_none_token_rejected(client, settings):
    now = int(datetime.now(timezone.utc).timestamp())
    unsigned = (_b64({"alg": "none", "typ": "JWT"}) + "." +
                _b64({"sub": "admin1", "role": "admin", "iss": settings.jwt_issuer,
                      "aud": settings.jwt_audience, "iat": now, "exp": now + 300}) + ".")
    assert client.get("/api/v1/auth/me", headers=bearer(unsigned)).status_code == 401


def test_expired_token_rejected(client, settings):
    issued = datetime.now(timezone.utc) - timedelta(minutes=31)   # lifetime is 30 min
    token, _ = create_access_token("operator1", Role.OPERATOR, settings, now=issued)
    r = client.get("/api/v1/auth/me", headers=bearer(token))
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_token_with_unknown_role_rejected(client, settings):
    now = datetime.now(timezone.utc)
    token = jwt.encode({"sub": "x", "role": "superuser", "iss": settings.jwt_issuer,
                        "aud": settings.jwt_audience, "iat": now, "exp": now + timedelta(minutes=5)},
                       settings.jwt_secret, algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers=bearer(token)).status_code == 401


# ---------- configuration ----------

def test_missing_or_short_secret_refused(monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("JWT_SECRET", "too-short")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError):
        get_settings()
    get_settings.cache_clear()
