# Auth service

Owner: B1 (Mariam Mohamed). LLD section 8.2. Paths, role names and response shapes follow F's OpenAPI file (base path `/api/v1`).

What it does now (W2):
- `POST /api/v1/auth/login` checks username and password and returns a signed JWT (HS256).
- Passwords are stored only as bcrypt hashes (cost 12).
- Tokens carry `sub`, `role`, `iss`, `aud`, `iat`, `nbf`, `exp`, `jti` and expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default 30).
- `GET /api/v1/auth/me` is a protected route: it returns 401 for a missing, malformed, tampered, wrongly signed, `alg=none`, expired or unknown-role token.
- `GET /health` for the compose health check.

Part 2 (W3):
- RBAC: every action is a permission (`app/rbac.py`), each role has a fixed set (the LLD 8.2 matrix). Routes use `Depends(require_permission(...))`. No or bad token gives 401, valid token with the wrong role gives 403.
- `GET /api/v1/auth/permissions`: the caller's role and permission list, so the frontend can choose screens.
- `GET /api/v1/auth/users`, `POST /api/v1/auth/users`: admin-only user management.
- CORS so the frontend can call the service from the browser (`CORS_ORIGINS`).
- Seeded users: one per role when `AUTH_DEMO_PASSWORD` is set.

## Roles (from LLD 8.2)

| Role value in token | Role |
|---|---|
| `operator` | Operator |
| `engineer` | Maintenance/Quality Engineer |
| `management` | Plant Management |
| `admin` | Admin |

## Configuration (environment variables)

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `JWT_SECRET` | yes | none | Signing key, at least 32 characters. The service refuses to start without it. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | 30 | Token lifetime |
| `JWT_ISSUER` | no | factory-eyes-auth | `iss` claim |
| `JWT_AUDIENCE` | no | factory-eyes-api | `aud` claim |
| `AUTH_DEMO_PASSWORD` | no | none | Local only: creates operator1, engineer1, manager1, admin1 with this password |
| `CORS_ORIGINS` | no | http://localhost:5173,http://localhost:3000 | Frontend origins allowed to call the service |

See the root `.env.example`. Never commit a real `.env`.

## Run locally

```bash
cd services/auth
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -v
export JWT_SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
export AUTH_DEMO_PASSWORD='Demo-Pass-123'
uvicorn app.main:app --reload --port 8000
```

Docs UI: http://localhost:8000/docs

## Inputs and outputs

Request:
```json
POST /api/v1/auth/login
{"username": "admin1", "password": "Demo-Pass-123"}
```
Response 200:
```json
{"access_token": "<JWT>", "token_type": "bearer", "expires_in": 1800,
 "user": {"username": "admin1", "name": "Admin One", "role": "admin"}}
```
Wrong username or password: 401 `{"detail": "Invalid username or password"}` (same message for both).
Bad or expired token on a protected route: 401 with `WWW-Authenticate: Bearer`.

## Role matrix (who has which permission)

LLD 8.2 plus the team decisions in OpenAPI v0.3.0. Each route's `x-permission` in the OpenAPI file says which permissions open it (any one is enough).

| Permission | Operator | Engineer | Management | Admin |
|---|---|---|---|---|
| view_live_status | yes | | | yes |
| view_defects | yes | yes | | yes |
| view_alarms, acknowledge_alerts | yes | yes | | yes |
| view_basic_oee | yes | | yes | yes |
| view_sensors, view_rul, view_rca, view_maintenance_history | | yes | | yes |
| add_maintenance_notes, close_maintenance_alerts | | yes | | yes |
| run_simulations, view_simulation_results | | yes | yes | yes |
| use_assistant | | yes | yes | yes |
| view_kpis, view_energy, view_oee, view_reports | | | yes | yes |
| view_audit_log, manage_users, manage_config | | | | yes |

## Protecting a route

```python
from app.rbac import Permission, require_permission

# copy the route's x-permission from the OpenAPI file; any one is enough
@router.get("/kpis")
def get_kpis(user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_BASIC_OEE,
                                                                     Permission.VIEW_OEE))]):
    ...
```

## Users in the database (W3, with B2's users table)

When `DATABASE_URL` is set, users are read from and written to the `users` table
(B2's migration 0003) through `factory_data`. Without it, users live in memory (tests, quick runs).

```powershell
pip install -e ..\database          # B2's factory_data library, once per venv
$env:DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@localhost:5433/DBNAME"
$env:AUTH_DEMO_PASSWORD = "Demo-Pass-123"
python -m app.seed                   # creates operator1, engineer1, manager1, admin1 (safe to re-run)
```
Database tests run only when `TEST_DATABASE_URL` points to an empty test database; otherwise they are skipped.

## Known limits (to fix later)
- No rate limiting or account lockout yet (W11 hardening).
- No refresh tokens or logout/revocation list yet.
