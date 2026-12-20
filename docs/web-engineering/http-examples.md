# Real request and response examples

Captured with `curl` against the running backend (`uvicorn app.main:app`) with the demo data from `scripts/seed_demo_team.py`. Tokens are shortened.

## 1. Sign in: `POST /api/auth/login`

```http
POST /api/auth/login
Content-Type: application/json

{"email": "owner@modelguard.example", "password": "********"}
```
```http
HTTP/1.1 200 OK
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY

{"mfa_required": false, "access_token": "eyJhbGciOiJIUzI1NiIs...", "token_type": "bearer", "mfa_token": null}
```
Wrong password: `HTTP/1.1 401 Unauthorized` with `{"detail": "Invalid credentials"}` (the same message whether the email or the password is wrong, so it does not reveal which accounts exist).

## 2. Search the inventory: `GET /api/models?q=card&status=challenge`

```http
GET /api/models?q=card&status=challenge
Authorization: Bearer eyJhbGciOi...
```
```http
HTTP/1.1 200 OK
content-type: application/json

[{"id": "59e71673-...", "name": "Card Fraud Detector", "status": "challenge", "tier": "tier_1", ...}]
```
Without the header: `401 Unauthorized`, `{"detail": "Not authenticated"}`.

## 3. Register a model with invalid input: `POST /api/models`

```http
POST /api/models
Authorization: Bearer eyJhbGciOi...   (Model Owner)
Content-Type: application/json

{"name": "  ", "purpose": "x", "methodology": "y"}
```
```http
HTTP/1.1 422 Unprocessable Content

{"detail": [{"type": "string_too_short", "loc": ["body", "name"], "msg": "String should have at least 3 characters", ...}]}
```
The same request from a Validator's token: `403 Forbidden`, `{"detail": "Requires one of roles: ['model_owner']"}`.

## 4. Illegal workflow move: `POST /api/models/{id}/workflow/sign-off`

```http
HTTP/1.1 409 Conflict

{"detail": "Model is in submitted; sign-off is only legal from under_review"}
```

## 5. Public demo request: `POST /api/contact-requests`

```http
POST /api/contact-requests
Content-Type: application/json

{"name": "Hamza Ali", "email": "hamza@bank.pk", "organisation": "Bank Alpha", "role": "Internal audit", "message": "", "acknowledged": true}
```
```http
HTTP/1.1 201 Created

{"id": "…", "name": "Hamza Ali", "email": "hamza@bank.pk", "organisation": "Bank Alpha", "role": "Internal audit", "message": "", "handled": false, "created_at": "2026-12-07T…"}
```
Sixth request from the same address inside 10 minutes: `429 Too Many Requests`.
