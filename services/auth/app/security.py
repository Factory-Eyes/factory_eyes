"""Checks access tokens made by Keycloak.

Keycloak signs each token with its PRIVATE key (RS256). We download Keycloak's
PUBLIC keys from its JWKS address and use them to check the signature.
We can check tokens, but we can never make one, so a leak of this service gives
an attacker nothing to sign with.
"""
from collections.abc import Callable

import jwt

from .config import Settings
from .roles import Role

ALGORITHMS = ["RS256"]  # pinned: blocks alg=none and the HS256-with-public-key trick

# If a user somehow has more than one Factory Eyes role, the strongest one wins.
ROLE_PRIORITY = [Role.ADMIN, Role.MANAGEMENT, Role.ENGINEER, Role.OPERATOR]


class InvalidTokenError(Exception):
    """The token is missing, malformed, tampered, expired, or not meant for us. Answer 401."""


class NoRoleError(Exception):
    """The token is valid, but the user has no Factory Eyes role in Keycloak. Answer 403."""


class KeyServerUnavailableError(Exception):
    """Keycloak's public keys could not be downloaded. Answer 503."""


KeyResolver = Callable[[str], object]  # token -> public key used to check it


def jwks_key_resolver(jwks_url: str) -> KeyResolver:
    """Download Keycloak's public keys once and cache them for 5 minutes."""
    client = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=300, timeout=5)

    def resolve(token: str) -> object:
        try:
            return client.get_signing_key_from_jwt(token).key
        except jwt.PyJWKClientConnectionError as exc:
            raise KeyServerUnavailableError(str(exc)) from exc
        except jwt.PyJWTError as exc:  # unknown key id, bad header, ...
            raise InvalidTokenError("unknown signing key") from exc

    return resolve


class TokenVerifier:
    def __init__(self, settings: Settings, key_resolver: KeyResolver | None = None) -> None:
        self.settings = settings
        self._resolve_key = key_resolver or jwks_key_resolver(settings.jwks_url)

    def verify(self, token: str) -> dict:
        """Return the token's claims if it is valid, else raise one of the errors above."""
        try:
            key = self._resolve_key(token)
            claims = jwt.decode(
                token,
                key,
                algorithms=ALGORITHMS,
                audience=self.settings.audience,
                issuer=self.settings.issuer,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise InvalidTokenError("token expired") from exc
        except jwt.PyJWTError as exc:
            raise InvalidTokenError("invalid token") from exc
        if claims.get("typ", "Bearer") != "Bearer":  # refuse ID tokens and refresh tokens
            raise InvalidTokenError("not an access token")
        return claims


def role_from_claims(claims: dict) -> Role:
    """Keycloak puts realm roles in realm_access.roles. Pick the Factory Eyes one."""
    roles = set(claims.get("realm_access", {}).get("roles", []))
    for role in ROLE_PRIORITY:
        if role.value in roles:
            return role
    raise NoRoleError("user has no Factory Eyes role")
