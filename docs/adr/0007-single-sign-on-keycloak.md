# ADR 0007: Log in with Keycloak (single sign-on) instead of our own login

**Status:** Proposed
**Date:** 2026-12-15
**Author:** Mariam Mohamed (B1)

## Context
The first auth service (W2, W3) had its own login route, stored bcrypt password hashes and signed
tokens with a shared secret (HS256). Our supervisor advised using a standard identity provider with
single sign-on, such as Okta or Keycloak, instead of building login ourselves.

## Decision
- Use **Keycloak 26** (open source, self-hosted, runs in our docker compose).
  Okta was not chosen: it is a cloud service, needs an account and internet access, and the factory
  data and users should stay on our own machines.
- Keycloak handles login, password storage, lockout after failed attempts, sessions and logout.
  It issues OpenID Connect access tokens signed with RS256.
- The dashboard logs in with the authorization code flow with PKCE (client `factory-eyes-frontend`).
- The auth service no longer has a login route or user table. It checks Keycloak tokens with
  Keycloak's public keys (JWKS): signature, issuer, audience `factory-eyes-api`, expiry, token type.
- The four LLD 8.2 roles are Keycloak realm roles. The role matrix stays in `services/auth/app/rbac.py`.

## Consequences
- No password ever reaches our services; no shared signing secret to leak.
- Users and roles are managed in the Keycloak admin console. The app `users` table is not used for login.
- One more container (Keycloak) in the stack, reachable only from this computer (127.0.0.1:8081).
- `POST /api/v1/auth/login` and `/api/v1/auth/users` are removed from the API.
- Before any real deployment: production mode with its own database, HTTPS, remove the dev client
  and demo users.
