# Security Checklist

Based on LLD section 8. Tick a box when it is merged to 'main' and tested.
Letters in brackets are the STRIDE threat it protects against:
**S** Spoofing (pretending to be someone), **T** Tampering (changing data), **I** Information disclosure (leaking data), **R** Repudiation (denying you did something, with no record to prove it), **D** Denial of service (making it unavailable), **E** Elevation of privilege (doing more than your role allows).

## 1. APIs

- [ ] (S) Every route needs a valid JWT, except login and health. *(B1, F, W3)*
- [ ] (S) Passwords are stored as bcrypt hashes, never plain text. *(B1, W2)*
- [ ] (S, T) Tampered, wrongly signed and expired tokens are rejected with 401. *(B1, W2)*
- [ ] (S) The JWT secret comes from an environment variable, not from git. *(B1, W2)*
- [ ] (E) Each route checks the user's role (see the role table below). Wrong role returns 403. *(B1, F, W3)*
- [ ] (T) All request inputs are validated (types, lengths, ranges). *(F, B2, W3)*
- [ ] (D) Login and API requests are rate limited. *(B1, W11)*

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
- [ ] (R) Logins (success and failure), data access and admin actions are written to an audit log: who, what, when, result. *(B1, W11)*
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

## 6. Network 

- [ ] Only the frontend and API ports are open to the host. *(B1, D, W5)*
- [ ] Kafka and databases are only on the internal Docker network. *(B1, D, W5)*
- [ ] Proof: a port scan from outside shows only frontend and API. *(B1, W5)*

## 7. AI boundary 

- [ ] OEE, energy and cost numbers are calculated only by the KPI code, never by an AI model. *(B2)*
- [ ] AI services cannot write to KPI or cost tables. *(B2, D)*
- [ ] The assistant only repeats numbers it retrieved; it never makes up a figure. *(A1)*