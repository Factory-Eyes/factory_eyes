"""Settings read from environment variables. No secret is needed any more:
Keycloak signs tokens with its private key, and we only need its public keys."""
import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    issuer: str      # who must have made the token, e.g. http://localhost:8081/realms/factory-eyes
    audience: str    # who the token must be for: this API
    jwks_url: str    # where Keycloak publishes its public keys


@lru_cache
def get_settings() -> Settings:
    issuer = os.environ.get("OIDC_ISSUER", "").rstrip("/")
    if not issuer:
        raise RuntimeError(
            "OIDC_ISSUER must be set, for example http://localhost:8081/realms/factory-eyes"
        )
    return Settings(
        issuer=issuer,
        audience=os.environ.get("OIDC_AUDIENCE", "factory-eyes-api"),
        # Inside Docker the service reaches Keycloak by its service name, so this can differ from the issuer.
        jwks_url=os.environ.get("OIDC_JWKS_URL") or f"{issuer}/protocol/openid-connect/certs",
    )
