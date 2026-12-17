"""Test setup. No Keycloak is needed: we make our own RSA key pair and sign
tokens that look exactly like Keycloak's. The app checks them with the public key."""
import os
import uuid
from datetime import UTC, datetime, timedelta

ISSUER = "http://localhost:8081/realms/factory-eyes"
AUDIENCE = "factory-eyes-api"
os.environ["OIDC_ISSUER"] = ISSUER  # set before the app is imported
os.environ["OIDC_AUDIENCE"] = AUDIENCE

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app
from app.security import TokenVerifier

# "Keycloak's" key pair for the tests, and a second one that plays an attacker.
KEYCLOAK_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ATTACKER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
KID = "test-key-1"

USERS = {  # username -> (Keycloak realm roles, display name)
    "operator1": (["operator"], "Operator One"),
    "engineer1": (["engineer"], "Engineer One"),
    "manager1": (["management"], "Manager One"),
    "admin1": (["admin"], "Admin One"),
}


def make_token(username="operator1", key=KEYCLOAK_KEY, algorithm="RS256", lifetime=timedelta(minutes=5),
               now=None, roles=None, **overrides) -> str:
    """Build an access token shaped like a real Keycloak one."""
    now = now or datetime.now(UTC)
    default_roles, name = USERS.get(username, (["operator"], username))
    claims = {
        "exp": now + lifetime, "iat": now, "jti": uuid.uuid4().hex,
        "iss": ISSUER, "aud": AUDIENCE, "sub": str(uuid.uuid4()), "typ": "Bearer",
        "azp": "factory-eyes-frontend",
        "realm_access": {"roles": (default_roles if roles is None else roles)
                         + ["offline_access", "default-roles-factory-eyes"]},
        "preferred_username": username, "name": name,
    }
    claims.update(overrides)
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": KID})


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def settings():
    get_settings.cache_clear()
    return get_settings()


@pytest.fixture
def verifier(settings):
    public_key = KEYCLOAK_KEY.public_key()
    return TokenVerifier(settings, key_resolver=lambda token: public_key)


@pytest.fixture
def client(verifier):
    return TestClient(create_app(verifier))
