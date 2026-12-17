# Architecture and protocols

Final Presentation, part B (architecture diagram, HTTP methods and status
codes, request lifecycle). Every request and response below was captured
from the running application on 17 December 2026 (local run, seeded demo
data). Tokens are truncated and the `date`/`server` headers are omitted.

## Architecture diagram

```mermaid
flowchart LR
    subgraph Client["Browser"]
        SPA["React 19 single-page app<br/>(TypeScript, React Router, axios)"]
    end

    subgraph Web["Front-end server"]
        NGINX["nginx<br/>static files + /api reverse proxy<br/>CSP and security headers"]
    end

    subgraph API["Back end (Python)"]
        FASTAPI["FastAPI + Uvicorn<br/>routes: auth, models, workflow,<br/>findings, metrics, documents,<br/>reports, audit-log, admin"]
        DEPS["Auth dependencies<br/>JWT check + role checks"]
        SERVICES["Services<br/>workflow state machine, metrics,<br/>drift alerts, audit chain, reports"]
    end

    DB[("PostgreSQL 16<br/>models, findings, metrics,<br/>audit_log (append-only),<br/>users, roles, notifications")]
    FILES[("Upload storage<br/>document versions")]

    SPA -- "HTTPS: GET/POST/PUT/PATCH JSON<br/>Authorization: Bearer JWT" --> NGINX
    NGINX -- "/api/* proxied" --> FASTAPI
    FASTAPI --> DEPS --> SERVICES
    SERVICES -- "SQLAlchemy 2<br/>(bound parameters)" --> DB
    SERVICES --> FILES
```

| Part | Technology | Responsibility |
|---|---|---|
| Client | React 19, TypeScript, Vite build, axios | Renders pages, keeps the JWT, sends JSON requests, downloads reports as files |
| Front-end server | nginx (Docker) / Render static site | Serves the built app, falls back to `index.html` for client routes, proxies `/api/` to the back end, sends the Content-Security-Policy |
| Back end | FastAPI, Pydantic v2, Uvicorn | Validates every request body, checks the caller's identity and role, runs the business rules |
| Database | PostgreSQL 16 via SQLAlchemy 2 and Alembic migrations | Stores all records; triggers make `audit_log` and other history tables append-only |
| File storage | Local disk volume (`uploads`) | Holds uploaded document versions (FR5) |
| External services | None at run time | Hosting is Render (see `deployment.md`); there is no third-party API in the request path |

The diagram source is Mermaid, so GitHub renders it directly on this page.

## HTTP methods used

The API has 37 routes. Records are never deleted through the API: history
tables are append-only (FR9), so changes are made with `PATCH`/`PUT`, and
there is no `DELETE` route on purpose.

| Method | Count | Meaning in this API | Examples |
|---|---|---|---|
| `GET` | 15 | Read data; never changes anything | `GET /api/models?q=&status=&tier=&sort=`, `GET /api/findings?status=open`, `GET /api/models/{id}/reports/audit-package` |
| `POST` | 14 | Create a record or run an action | `POST /api/auth/login`, `POST /api/models`, `POST /api/models/{id}/findings`, `POST /api/models/{id}/workflow/challenge` |
| `PATCH` | 5 | Change part of an existing record | `PATCH /api/models/{id}` (edit details), `PATCH /api/models/{id}/tier`, `PATCH /api/findings/{id}/status` |
| `PUT` | 3 | Replace a value as a whole (idempotent) | `PUT /api/models/{id}/drift-thresholds`, `PUT /api/admin/users/{id}/roles` |

## Status codes used

| Code | When the API sends it |
|---|---|
| `200 OK` | Successful read or update |
| `201 Created` | A new model, finding, metric, user or document version was stored |
| `400 Bad Request` | A request that is valid but not allowed in the current state (e.g. turning off two-factor when it is not on: "MFA is not enabled") |
| `401 Unauthorized` | No token, an expired token, or a wrong password |
| `403 Forbidden` | Signed in, but the role is not allowed (e.g. a Model Owner trying to set a drift threshold) |
| `404 Not Found` | The model, finding or document does not exist |
| `409 Conflict` | A workflow move that breaks the state machine's rules (e.g. an owner validating their own model) |
| `413 Payload Too Large` / `415 Unsupported Media Type` | Uploads over 10 MB, or of a type that is not allowed |
| `422 Unprocessable Content` | Validation failed: missing fields, text too short, NaN in metric data |
| `429 Too Many Requests` | Login, MFA or contact-form rate limit reached |

## Real request and response examples

### 1. Sign in: `POST /api/auth/login` → `200 OK`

```http
POST /api/auth/login HTTP/1.1
Content-Type: application/json

{"email": "owner@modelguard.example", "password": "********"}
```

```http
HTTP/1.1 200 OK
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
referrer-policy: no-referrer
cache-control: no-store

{"mfa_required":false,"access_token":"eyJhbGciOi...(truncated)","token_type":"bearer","mfa_token":null}
```

The same request with a wrong password returns
`401 Unauthorized` with `{"detail":"Invalid credentials"}`. The message is
the same whether the email exists or not, so it does not reveal accounts.

### 2. Register a model: `POST /api/models` → `201 Created`

```http
POST /api/models HTTP/1.1
Authorization: Bearer eyJhbGciOi...
Content-Type: application/json

{"name":"Mortgage PD Model","purpose":"Probability of default for retail mortgages","methodology":"Logistic regression on 24-month performance window"}
```

```http
HTTP/1.1 201 Created
content-type: application/json

{"id":"b788a506-a2ef-456f-bcda-8dbb6c2bb381","name":"Mortgage PD Model","owner_id":"4fcaf8b6-f791-4934-b8e5-ae0c0a1a41ae","assigned_validator_id":null,"purpose":"Probability of default for retail mortgages","methodology":"Logistic regression on 24-month performance window","data_lineage":"","tier":"tier_3","tier_rationale":"","status":"submitted","created_at":"2026-12-17T17:48:53.080276Z","updated_at":"2026-12-17T17:48:53.080276Z"}
```

### 3. Server-side validation: `POST /api/models` → `422`

```http
POST /api/models HTTP/1.1
Authorization: Bearer eyJhbGciOi...
Content-Type: application/json

{"name":"","purpose":"x"}
```

```http
HTTP/1.1 422 Unprocessable Content
content-type: application/json

{"detail":[{"type":"string_too_short","loc":["body","name"],"msg":"String should have at least 3 characters","input":"","ctx":{"min_length":3}},{"type":"missing","loc":["body","methodology"],"msg":"Field required","input":{"name":"","purpose":"x"}}]}
```

The front end turns this list into messages next to each field
(`errorMessage()` in `frontend/src/api/client.ts`).

### 4. Business rule: owner tries to validate their own model → `409 Conflict`

```http
POST /api/models/b788a506-a2ef-456f-bcda-8dbb6c2bb381/workflow/submit-to-review HTTP/1.1
Authorization: Bearer (Model Owner's token)
Content-Type: application/json

{"note":""}
```

```http
HTTP/1.1 409 Conflict
content-type: application/json

{"detail":"Only a Validator can move a model into review"}
```

The same request with a Validator's token returns `200 OK` and the model
with `"status":"under_review"`.

### 5. Findings tracker with a database filter: `GET /api/findings?status=open&limit=2` → `200 OK`

```http
HTTP/1.1 200 OK
content-type: application/json

[{"id":"60dd1890-1bb0-4937-862d-46340184ded5","model_id":"915a1b5a-2005-4cc2-86a0-839a7a5150f7","description":"Reject inference approach is undocumented","assigned_to":"4fcaf8b6-...","created_by":"2ea431a4-...","status":"open","due_date":"2026-12-22","created_at":"2026-12-17T17:42:00.748269Z","resolved_at":null,"model_name":"SME Credit Scorecard","assignee_name":"Sara Khan"}, ...]
```

### 6. Not found, no token, too many attempts

| Request | Response |
|---|---|
| `GET /api/models/00000000-0000-0000-0000-000000000000/findings` | `404 Not Found` `{"detail":"Model not found"}` |
| `GET /api/models` with no `Authorization` header | `401 Unauthorized`, `www-authenticate: Bearer`, `{"detail":"Not authenticated"}` |
| 21st wrong-password `POST /api/auth/login` within a minute | `429 Too Many Requests` `{"detail":"Too many login attempts. Try again in a minute."}` |

## Request lifecycle: downloading a model's audit-package PDF

This traces one user action, from the click to the downloaded file, through
every layer.

1. **Browser.** On the Reports page the user picks a model and clicks
   *Generate PDF*. `ReportsPage.tsx` sets the button to *Generating...* and
   calls `downloadFile("/models/{id}/reports/audit-package", ...)`.
2. **HTTP request.** axios (`frontend/src/api/client.ts`) sends
   `GET /api/models/{id}/reports/audit-package` with
   `Authorization: Bearer <JWT>` and `responseType: "blob"`.
3. **Front-end server.** In the Docker setup, nginx matches
   `location /api/` and proxies the request to the FastAPI container
   (`frontend/nginx.conf`). On Render the static site calls the API's own
   HTTPS address directly (`VITE_API_BASE_URL`, set in `render.yaml`).
4. **Authentication.** FastAPI runs the `get_current_user` dependency
   (`backend/app/api/deps.py`). It verifies the JWT's signature and expiry,
   rejects a half-finished MFA token, and loads the user from the `users`
   table. A bad token stops here with `401`.
5. **Route.** `get_model_audit_package` (`backend/app/api/routes/reports.py`)
   loads the model by primary key. A missing model stops here with `404`.
6. **Database reads.** `generate_model_audit_package_pdf`
   (`backend/app/services/reports.py`) runs SELECTs against `models`,
   `users`, `workflow_transitions`, `findings`, `metrics` and `audit_log`.
   All values are bound parameters, so no user text is ever pasted into SQL.
7. **PDF.** ReportLab builds the PDF in memory. User-entered text such as
   the model name is XML-escaped first, so a name like `Credit <b>Score`
   cannot break the document.
8. **Database write.** The export is recorded with
   `write_audit_log(action="export_audit_package")`. That function takes a
   PostgreSQL advisory lock, reads the newest entry's hash, computes this
   entry's SHA-256 hash over its content plus the previous hash, and inserts
   it. `COMMIT` ends the transaction.
9. **HTTP response.** `200 OK` with `Content-Type: application/pdf` and
   `Content-Disposition: attachment; filename="modelguard-audit-package-<name>.pdf"`
   (the name is reduced to safe characters), plus the security headers added
   by the middleware in `backend/app/main.py`.
10. **Back in the browser.** `downloadFile` reads the filename from the
    header, turns the response into a Blob URL and clicks a temporary link,
    so the browser saves the file. The page shows the toast *Report
    downloaded.* and reloads *Recent exports* with
    `GET /api/audit-log?category=report`, which now includes this export.

If anything fails (for example `404`), the error body arrives as a Blob too;
`ReportsPage` parses it and shows the server's own message in the toast.
