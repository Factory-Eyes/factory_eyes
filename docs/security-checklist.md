# Security Checklist

Based on LLD section 8. Tick a box when it is merged to 'main' and tested.
Letters in brackets are the STRIDE threat it protects against:
**S** Spoofing (pretending to be someone), **T** Tampering (changing data), **I** Information disclosure (leaking data), **R** Repudiation (denying you did something, with no record to prove it), **D** Denial of service (making it unavailable), **E** Elevation of privilege (doing more than your role allows).

## 1. Login and APIs

Login is done by Keycloak (single sign-on, ADR 0007). Our services never see passwords.

- [ ] (S) Every route needs a valid Keycloak access token, except health. *(B1, F, W3)*
- [ ] (S) Passwords are stored and checked only by Keycloak, never by our services. *(B1)*
- [ ] (S) Password policy: at least 12 characters with upper case, lower case and a digit. *(B1)*
- [ ] (S, D) Keycloak locks an account for a while after 5 wrong passwords (brute-force protection). *(B1)*
- [ ] (S, T) Tokens are checked with Keycloak's public key (RS256 only). Edited, wrongly signed, expired, wrong-issuer and wrong-audience tokens get 401. *(B1)*
- [ ] (S) Access tokens live 5 minutes; a session ends after 30 minutes without activity. *(B1)*
- [ ] (S) The dashboard logs in with the authorization code flow with PKCE; no password grant. *(B1, F)*
- [ ] (S, E) The Keycloak admin password comes from `.env`, not from git, and the admin console is only reachable from this computer. *(B1, D)*
- [ ] (E) Each route checks the user's role (see the role table below). Wrong role returns 403. *(B1, F, W3)*
- [ ] (T) All request inputs are validated (types, lengths, ranges). *(F, B2, W3)*
- [ ] (D) API requests are rate limited. *(B1, W11)*
- [ ] (S) Before any real deployment: remove the dev client `factory-eyes-dev` and the demo users, run Keycloak in production mode with HTTPS. *(B1, W11)*

## 2. Dashboards

- [ ] (S) No valid token means the user is sent to the login page. *(F, W3)*
- [ ] (I) Permissions are checked in the backend, not just by hiding buttons in the UI. *(F, B1, W3)*
- [ ] (I) Each role only sees its own screens. *(F, W4)*
- [ ] (I) The browser talks to the API over HTTPS. *(B1, D, W11)*

## 3. Database and storage

- [ ] (I) Databases and MinIO have no ports open to the outside. *(D, B1, W5)*
- [ ] (T, I) Each service uses its own DB user with only the rights it needs. *(B2, D, W2)*
- [ ] (I) DB and MinIO passwords are not in git. *(D, W1)*
- [ ] (I) ElSewedy data files are never committed to git or shared publicly. *(B1, W1)*
- [ ] (R) Logins (success and failure) and user/role changes are recorded by Keycloak events. *(B1)*
- [ ] (R) Data access and admin actions in our services are written to an audit log: who, what, when, result. *(B1, W11)*
- [ ] (R, T) Normal users and services cannot edit or delete audit log records. *(B1, B2, W11)*

## 4. Kafka

- [ ] (I, S) Kafka has no port open to the outside. *(D, B1, W5)*
- [ ] (S) Only the services that need a topic can read or write it. *(D, W8)*
- [ ] (T) Every message is checked against its schema; bad messages go to 'dead-letter'. *(D, B1, W8)*
- [ ] (R) Every message carries 'source' and 'provenance', so we always know which service sent it. *(D, W1)*

## 5. Roles (who can do what)

|   Role   |   Can see   | Can do |
|----------|-------------|--------|
| Operator | Live status, defects, alarms, basic OEE | Acknowledge alerts |
| Maintenance/Quality Engineer | Sensors, defects, RUL, root cause, maintenance history | Add maintenance notes, close maintenance alerts |
| Plant Management | KPIs, energy, OEE, reports, simulation results | Run what-if simulations |
| Admin | Everything | Manage users and settings |

Roles are given to users in Keycloak (realm roles). What each role may do is decided in `services/auth/app/rbac.py`.

## 6. Network 

- [ ] Only the frontend, API and Keycloak login ports are open to the host. *(B1, D, W5)*
- [ ] Kafka and databases are only on the internal Docker network. *(B1, D, W5)*
- [ ] Proof: a port scan from outside shows only frontend and API. *(B1, W5)*

## 7. AI boundary 

- [ ] OEE, energy and cost numbers are calculated only by the KPI code, never by an AI model. *(B2)*
- [ ] AI services cannot write to KPI or cost tables. *(B2, D)*
- [ ] The assistant only repeats numbers it retrieved; it never makes up a figure. *(A1)*