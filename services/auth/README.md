# Auth service

Owner: B1 (Mariam Mohamed). LLD section 8.2, updated for single sign-on (SSO) with Keycloak (ADR 0007).
Paths and role names follow F's OpenAPI file (base path `/api/v1`).

## How login works now

1. The user opens the dashboard and is sent to **Keycloak** (http://localhost:8081) to log in.
2. Keycloak checks the password (it stores the hashes, locks out repeated wrong guesses) and gives the
   dashboard an **access token** signed with Keycloak's private key (RS256).
3. The dashboard sends that token with every API call: `Authorization: Bearer <token>`.
4. This service checks the token with Keycloak's **public** key (downloaded from its JWKS address),
   reads the role, and allows or refuses the request with the role matrix (`app/rbac.py`).

This service never sees a password and cannot make tokens.

## What it does

- `GET /api/v1/auth/me`: who am I (username, name, role).
- `GET /api/v1/auth/permissions`: my role and my permission list, so the frontend can choose screens.
- `GET /health`: for the Docker health check.
- `require_permission(...)` (in `app/rbac.py`): other services' routes use it. Any one listed permission is enough.

Answers:

| Situation | Status |
|---|---|
| Valid token, role allowed | 200 |
| No token, bad signature, edited, expired, wrong issuer, wrong audience, `alg=none`, ID or refresh token | 401 |
| Valid token, role not allowed, or user has no Factory Eyes role | 403 |
| Keycloak cannot be reached to download keys | 503 |

## Keycloak setup (infra/keycloak/factory-eyes-realm.json)

- Realm `factory-eyes` with realm roles `operator`, `engineer`, `management`, `admin`.
- Client `factory-eyes-frontend`: public, authorization code flow with PKCE (S256), for the dashboard.
- Client `factory-eyes-dev`: **development only**, allows getting a token with username and password for testing.
- Both clients add `factory-eyes-api` to the token's audience.
- Password policy: 12+ characters, upper, lower, digit, not the username. Brute-force lockout after 5 failures.
- Access tokens live 5 minutes; the dashboard refreshes them silently. Session ends after 30 minutes idle.
- Login and admin events are recorded (audit trail).
- Demo users `operator1`, `engineer1`, `manager1`, `admin1`, password `FactoryEyes-Demo-1`. **Local development only.**

To add a user or change a role: Keycloak admin console http://localhost:8081/admin, realm *factory-eyes*, Users.

## Configuration (environment variables)

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `OIDC_ISSUER` | yes | none | Keycloak realm address that tokens must come from, e.g. `http://localhost:8081/realms/factory-eyes` |
| `OIDC_AUDIENCE` | no | `factory-eyes-api` | Tokens must be made for this audience |
| `OIDC_JWKS_URL` | no | `<OIDC_ISSUER>/protocol/openid-connect/certs` | Where to download Keycloak's public keys (in Docker: `http://keycloak:8080/...`) |
| `CORS_ORIGINS` | no | `http://localhost:5173,http://localhost:3000` | Frontend origins allowed to call the service |

No secret is needed by this service any more.

## Run locally (Windows PowerShell)

```powershell
docker compose up -d keycloak                     # from the repo root; wait about 30 seconds
cd services/auth
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -v                                         # works without Keycloak
$env:KEYCLOAK_TEST_URL = "http://localhost:8081"
pytest -v                                         # also runs the tests against the real Keycloak
$env:OIDC_ISSUER = "http://localhost:8081/realms/factory-eyes"
uvicorn app.main:app --reload --port 8000
```

## Role matrix (who has which permission)

See `app/rbac.py` and the table in `docs/security-checklist.md`. Unchanged by the move to Keycloak:
Keycloak only says *which role* the user has; this service decides *what that role may do*.
