# ModelGuard

![Backend](https://img.shields.io/badge/backend-FastAPI-009688)
![Frontend](https://img.shields.io/badge/frontend-React%2019%20%2B%20TypeScript-3178C6)
![Database](https://img.shields.io/badge/database-PostgreSQL%2016-336791)

> A model risk management platform that keeps every model, validation decision, drift alert and finding in one system of record, with history that cannot be quietly rewritten.

---

## Why is it needed

Banks, fintechs and quant teams rely on models to approve loans, flag fraud and set provisions. Those models age: the population they score changes, assumptions stop holding and nobody notices until losses appear. The usual way of governing them is a spreadsheet of models, an email thread of review comments and a shared folder of documents. Nobody can say for certain who approved what, or whether the record was edited afterwards.

ModelGuard replaces that with one application. Each model has an owner, a risk tier and a validation status. Status only changes through a fixed workflow with role checks. Performance metrics are compared against thresholds, and every important write lands in an append-only, hash-chained audit log.

---

## Who It's For

- **Model owners** who register models and respond to challenges.
- **Validators** who review models independently and record findings.
- **MRM committees** who assign risk tiers and sign models off.
- **Auditors** who need read-only access to a trustworthy history.
- **Administrators** who manage accounts, roles and system settings.

---

## How It Maps to Model Risk Practice

| Practice | ModelGuard equivalent |
|---|---|
| Model inventory | Models page: owner, tier, status, latest PSI, open findings |
| Materiality tiering | Tier 1 to 3 with a mandatory written rationale |
| Independent validation | Validator role; an owner can never validate their own model |
| Effective challenge | Challenge state with a mandatory reason, which creates a finding |
| Ongoing monitoring | PSI, KS, AUC, Gini and Brier backtest against thresholds |
| Issue tracking | Findings with assignee, due date and status |
| Audit evidence | Append-only log, per-model PDF package, Excel export |

The regulatory reference page maps these controls to guidance themes (SR 11-7, OCC 2011-12, SS1/23). The mapping is illustrative and is not compliance advice.

---

## Architecture

```
┌────────────────────────────────────────────────────────────┐
│                        Browser                             │
│        Public site  ·  Signed-in app (5 roles)             │
└──────────────────────────┬─────────────────────────────────┘
                           │  JSON over HTTP, Bearer JWT
                           ▼
┌────────────────────────────────────────────────────────────┐
│                   FastAPI application                      │
│                                                            │
│  Middleware   CORS allow-list · security headers           │
│  Routers      auth · models · workflow · findings ·        │
│               documents · metrics · reports · audit · ...  │
│  Guards       token check · role check · rate limit        │
│  Schemas      Pydantic validation                          │
│  Services     workflow · metrics · drift · audit · reports │
└─────────────┬──────────────────────────────┬───────────────┘
              │ SQLAlchemy                   │ files
              ▼                              ▼
┌──────────────────────────────┐   ┌──────────────────────┐
│        PostgreSQL 16         │   │   Document storage   │
│  relational schema           │   │   one folder per     │
│  append-only triggers        │   │   model              │
│  rate limit counters         │   └──────────────────────┘
└──────────────────────────────┘
```

### Validation workflow

```
SUBMITTED ──validator──▶ UNDER REVIEW ──committee──▶ SIGNED OFF
                           │      ▲
          assigned         │      │   owner responds
          validator        ▼      │
                          CHALLENGE
```

A signed-off state cannot be reached directly from a challenge. Every transition is written to the workflow history and the audit log in the same transaction, and the model row is locked while it changes.

---

## Screenshots

All screenshots use the seeded demo data.

### Public site and sign-in
![Home page](images/home.png)
![Platform page](images/platform.png)
![Sign in](images/login.png)

### Dashboard and notifications
![Dashboard](images/dashboard.png)
![Notifications](images/notifications.png)

### Model inventory and model detail
![Model inventory](images/models.png)
![Monitoring with drift alert](images/model-overview.png)
![Model in challenge](images/model-challenge.png)
![Model audit trail](images/tab-audit.png)
![Document versions](images/tab-documents.png)

### Findings, reports and regulatory reference
![Findings tracker](images/findings.png)
![Reports and export](images/reports.png)
![Regulatory reference](images/regulatory.png)

### Administration and security
![Administration](images/admin.png)
![Two-factor authentication](images/security.png)

### Small screens
<img src="images/mobile-dashboard.png" alt="Dashboard on a phone" width="320">

---

## Key Design Decisions

**The server decides, the interface only reflects.** Buttons are disabled with a reason, but every rule is enforced again in the API, so calling an endpoint directly gains nothing.

**One code path changes model status.** Only the workflow service writes it. There is no general "set status" endpoint, so an illegal jump returns `409 Conflict`.

**Separation of duties per model, not just per role.** A user may hold several roles, but still cannot validate or sign off a model they own.

**Immutability in the database.** Triggers reject `UPDATE`, `DELETE` and `TRUNCATE` on the audit log, workflow history and documents. A bug in application code cannot rewrite them.

**Hash chaining on top of triggers.** Each audit entry stores the hash of the one before it, so an edit made after disabling a trigger is still detectable.

**Rate limiting in PostgreSQL.** Counters are shared by all workers without adding Redis. An advisory lock per key closes the check-then-insert race.

**No invented thresholds.** PSI has a default of 0.2 that an admin can change. KS, AUC, Gini and backtest alert only once someone sets a threshold for that model.

---

## Security

### Sign-in
Passwords are stored as salted bcrypt hashes. An unknown email still costs one bcrypt check, so response time does not reveal which accounts exist. Sessions are signed JWTs that expire after 8 hours.

### Two-factor authentication
Optional TOTP with one-time recovery codes. After the password step the user gets a 5-minute token that only the verification endpoint accepts.

### Rate limiting

| Endpoint | Limit |
|---|---|
| Login | 20 per minute, per IP and per account |
| Two-factor verification | 5 per 5 minutes, per account |
| Demo request form | 5 per 10 minutes per IP, plus an overall cap |

Requests over the limit receive `429 Too Many Requests`.

### Tamper resistance
A direct database edit is refused:

```
ERROR:  audit_log is append-only: UPDATE is not permitted (see app/db/append_only.sql)
```

The chain can be checked at any time:

```
$ python -m scripts.verify_audit_chain
OK: 32 chained audit_log entries verified, chain intact.
```

### Input, uploads and exports
- Pydantic validates every request body; SQLAlchemy binds all query parameters.
- React renders API data as text; there is no `dangerouslySetInnerHTML`.
- Uploads are limited to approved document types and 10 MB, with sanitised filenames.
- Excel strings are stored as text to block formula injection; PDF text is escaped.

### Headers and secrets
`X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Cache-Control: no-store`, HSTS behind HTTPS and a Content-Security-Policy on the front end. CORS uses an explicit allow-list. Secrets come from the environment and have no defaults.

---

## Threat Model

**What ModelGuard protects against**

- *Password guessing*: rate limits and optional two-factor.
- *Privilege misuse*: role and ownership checks on the server.
- *Rewriting history*: append-only triggers and the hash chain.
- *Injection and hostile uploads*: bound queries, validation, type and size limits.

**What it does not protect against**

- A successful XSS could read the token, which is kept in `localStorage`.
- Tokens cannot be revoked before expiry, and TOTP secrets are not encrypted at rest.
- The chain does not detect removal of the newest entries, and the database owner could disable the triggers.
- Every signed-in user can read all model records and the audit log.
- Uploads are not virus scanned.

**What a production hardening pass would add**

- httpOnly cookie sessions and token revocation.
- Encrypted TOTP secrets and a restricted database role.
- Password change and reset, and upload scanning.

---

## Performance

API latency on a single development machine, one Uvicorn process, seeded data (`backend/scripts/load_test.py`). This is a smoke test, not a capacity plan.

| Scenario | Concurrency | Requests | Throughput | p50 | p95 |
|---|---|---|---|---|---|
| `GET /models` | 10 | 200 | 146.5 req/s | 61 ms | 122 ms |
| `GET /models/{id}/metrics` | 10 | 200 | 120.0 req/s | 76 ms | 146 ms |
| `GET /models/{id}/drift-thresholds/effective` | 10 | 200 | 124.6 req/s | 73 ms | 129 ms |
| `POST /auth/login` | 2 | 10 | 7.1 req/s | 277 ms | 291 ms |

Login is slow on purpose because of bcrypt.

Lighthouse (mobile preset, production build):

| Page | Performance | Accessibility | Best practices | SEO |
|---|---|---|---|---|
| Home | 93 | 100 | 100 | 100 |
| Contact | 94 | 100 | 100 | 100 |
| Sign in | 98 | 100 | 100 | 100 |

---

## Stack

| Component | Technology |
|---|---|
| Front end | React 19, TypeScript, Vite, React Router 7, axios |
| Styling | One stylesheet, self-hosted Lora, Inter and IBM Plex Mono |
| Back end | Python 3.11, FastAPI, Pydantic v2, Uvicorn |
| Database | PostgreSQL 16, SQLAlchemy 2, Alembic |
| Authentication | PyJWT, passlib (bcrypt), pyotp, qrcode |
| Metrics and reports | NumPy, SciPy, scikit-learn, ReportLab, openpyxl |
| Testing | pytest, Vitest, React Testing Library, Playwright, axe-core |
| Delivery | Docker Compose, nginx, GitHub Actions, Render blueprint |

---

## Docker

```bash
cp .env.example .env     # set POSTGRES_PASSWORD, JWT_SECRET_KEY and the SEED_* passwords
docker compose up --build
```

- App: http://localhost:8080
- API docs: http://localhost:8000/docs

On start the backend runs migrations, applies the append-only triggers and seeds the data. Demo accounts are created when `SEED_DEMO_PASSWORD` is set.

---

## Prerequisites

- Python 3.11+
- Node.js 22+
- PostgreSQL 16

---

## Setup

```sql
CREATE ROLE modelguard WITH LOGIN PASSWORD 'choose-a-password' CREATEDB;
CREATE DATABASE modelguard OWNER modelguard;
```

```bash
cd backend
cp .env.example .env            # DATABASE_URL, JWT_SECRET_KEY, SEED_* passwords
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python -m scripts.apply_append_only
python -m scripts.seed_admin
python -m scripts.seed_regulatory_mappings
python -m scripts.seed_demo_team   # optional demo accounts and models
```

## Running

```bash
# Terminal 1
cd backend && uvicorn app.main:app --reload

# Terminal 2
cd frontend && npm install && npm run dev
```

Open **http://localhost:5173**. The dev server proxies `/api` to port 8000.

| Email | Role |
|---|---|
| admin@modelguard.example | Admin (`SEED_ADMIN_PASSWORD`) |
| owner@modelguard.example | Model Owner |
| validator@modelguard.example | Validator |
| committee@modelguard.example | MRM Committee |
| auditor@modelguard.example | Auditor |

The last four share `SEED_DEMO_PASSWORD`. No password is stored in the repository.

---

## Testing

```bash
cd backend && pytest                                  # 116 tests
cd frontend && npm test                               # 35 component tests
cd frontend && npm run lint && npm run build
```

For the 36 end-to-end browser flows, seed a fresh database, start the API, then:

```bash
cd frontend
npm run build && npm run preview      # keep running
npm run e2e                           # second terminal, with SEED_* passwords set
```

The API must allow the preview origin: `CORS_ALLOWED_ORIGINS=http://127.0.0.1:4173`.
Build the front end with `VITE_API_BASE_URL=http://127.0.0.1:8000/api` so the preview can reach it.

With the same setup running, `npm run e2e:a11y` checks every page at 1440, 768 and 390 px (overflow, console errors, WCAG A/AA), and `npm run audit:a11y` runs axe-core on 14 pages.

The full test table, bug list and results are in [docs/web-engineering/testing.md](docs/web-engineering/testing.md).

---

## Project Structure

```
backend/
  app/
    api/routes/   HTTP endpoints
    core/         settings, passwords and JWT, MFA, rate limiting, storage
    db/           session and append_only.sql
    models/       database tables
    schemas/      request and response validation
    services/     workflow, metrics, drift, audit, reports
  alembic/        migrations
  scripts/        seeding, chain verification, load test
  tests/          pytest suite
frontend/
  src/
    api/          HTTP client and types
    auth/         session and route guards
    components/   layouts, dialogs, chart, notifications
    pages/        application and public pages
    styles/       modelguard.css
  e2e/            Playwright flows
docs/             workflow rules, scope decisions, test notes, development history
  web-engineering/  CS344 evidence: architecture, HTTP examples, security, testing, performance, deployment
```

---

## Team

Iman Naeem, Laiba Nasir, Ailya Zainab
