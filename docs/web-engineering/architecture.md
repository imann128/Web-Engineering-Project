# Architecture and protocols

![ModelGuard architecture](architecture.svg)

## Components

- **Client:** a React 19 + TypeScript single-page app built with Vite. Public pages (Home, Platform, About, Contact) and sign-in load first; every signed-in page is a separate code-split chunk. All styling comes from one external stylesheet, `frontend/src/styles/modelguard.css` (the A02 design system).
- **Web server:** nginx in Docker (or the Vite dev server locally). It serves the built files, sends any unknown path to `index.html` so client-side routes survive a refresh, and proxies `/api/*` to the backend, so the browser only ever talks to one origin.
- **API server:** FastAPI on Uvicorn. Each request passes through middleware (CORS allow-list, security headers), is validated by a Pydantic schema, is authenticated and role-checked by dependencies in `app/api/deps.py`, and then runs service code (`app/services/*`) through SQLAlchemy.
- **Database:** PostgreSQL 16, schema managed by Alembic migrations (`backend/alembic/versions`). `audit_log`, `workflow_transitions` and `documents` are protected by triggers that reject UPDATE, DELETE and TRUNCATE (`app/db/append_only.sql`).
- **File storage:** uploaded model documents are written under `backend/storage/documents/<model id>/`.
- **External services:** none at runtime. Fonts and images are bundled. The only outside parties are the user's authenticator app (TOTP codes are computed offline) and GitHub Actions for CI.

## HTTP methods used

| Method | Used for | Example |
|---|---|---|
| GET | Read data, never changes state | `GET /api/models?q=card&status=challenge` |
| POST | Create something or trigger an action | `POST /api/models`, `POST /api/models/{id}/workflow/challenge` |
| PUT | Replace a whole value | `PUT /api/admin/users/{id}/roles` (full role set) |
| PATCH | Change part of a record | `PATCH /api/findings/{id}/status`, `PATCH /api/models/{id}/tier` |

There is deliberately no DELETE route: models, findings and the audit trail are kept for the record.

## Status codes used

| Code | Meaning in ModelGuard |
|---|---|
| 200 OK | Read or update succeeded |
| 201 Created | New model, finding, document, user or demo request stored |
| 401 Unauthorized | Missing, expired or invalid token, or wrong password |
| 403 Forbidden | Signed in but the role is not allowed (for example a Validator registering a model) |
| 404 Not Found | The model, finding or document id does not exist |
| 409 Conflict | Illegal workflow move (for example sign-off while a model is still Submitted) or email already registered |
| 413 / 415 | Upload larger than 10 MB / file type not allowed |
| 422 Unprocessable Content | Request body or query failed validation (blank name, bad email, unknown status filter) |
| 429 Too Many Requests | Login, MFA or Contact form rate limit hit |

Real captured examples are in [http-examples.md](http-examples.md).

## Request lifecycle: a Validator raises a challenge

1. **Browser:** the Validator opens a model, clicks *Raise challenge*, types a reason and confirms. `ModelDetailPage.tsx` checks the reason is not empty, then calls `api.post("/models/{id}/workflow/challenge", { reason })`.
2. **axios interceptor** (`api/client.ts`) adds `Authorization: Bearer <JWT>` from localStorage and sends `POST /api/models/{id}/workflow/challenge` with a JSON body.
3. **nginx / Vite** forwards `/api/...` to FastAPI on port 8000.
4. **FastAPI middleware** applies CORS and adds `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy` headers to the response.
5. **Validation:** FastAPI parses the path id as a UUID and the body against `ReasonBody`. A malformed id or body returns 422 here.
6. **Authentication and RBAC:** `get_current_user` decodes and verifies the JWT signature and expiry and loads the user (401 if anything fails). The service then checks the caller is the validator assigned to this model.
7. **Business rules:** `services/workflow.raise_challenge` checks the model is *Under review* (409 otherwise) and the reason is not blank.
8. **Database, in one transaction:** a `findings` row assigned to the owner, a `workflow_transitions` row, the new model status, an `audit_log` row (hash-chained to the previous one) and a notification for the owner. Any failure rolls back all of it.
9. **Response:** `200 OK` with the updated model as JSON.
10. **Browser:** the page reloads the model, findings, metrics and audit trail, shows a toast, and the stepper moves to *Challenge*. The owner sees the notification bell count increase on their next load.
