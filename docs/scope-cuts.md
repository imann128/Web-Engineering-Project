# Scope cuts

What this build deliberately does not do, and why. Updated on
17 December 2026 to match the code: the earlier version of this file was
written before the second phase of work and listed several gaps that have
since been closed (see *Closed since the first version* at the end).
Cross-referenced from `docs/web-engineering/security.md` (*Known limits*)
and `docs/load-test-results.md`.

## Not built: compliance and infrastructure postures

These are production or audit outcomes, not code. The spec (Section 4)
says to state them as design intent, not as delivered features.

- **No SSO/SAML/OIDC (NFR5, partly).** Sign-in is email and password, with
  optional TOTP two-factor. `users.email` stays the single identity field so
  an identity-provider subject could be added later without a schema
  rewrite.
- **No certified GDPR or SOC 2 compliance (NFR7).** Design choices go in
  the same direction (access logging, hashed passwords, HTTPS on Render,
  no secrets in the repository), but compliance is something a third party
  certifies, not something code can claim.
- **No uptime target (NFR8).** Not applicable to an academic prototype on
  a free hosting plan, which sleeps when idle.
- **No structured logging, APM or error tracking.** Uvicorn's access log is
  the only operational visibility.
- **No documented backup or disaster-recovery procedure** for the database.
- **Load testing is a smoke test.** `backend/scripts/load_test.py` runs
  against one local server process; its numbers are not a capacity plan.

## Not built: authentication and accounts

- **No password reset, password change or email verification.** An Admin
  creates every account (FR13). Self-service reset needs reliable email
  delivery, which was cut with email notifications.
- **No account lockout.** Login is throttled per IP and per account
  (20 attempts per minute), but an account is never locked: lockout would
  let anyone who knows a colleague's email lock them out.
- **Sessions are 8-hour JWTs kept in `localStorage`.** There is no token
  revocation before expiry, no refresh token and no warning before a
  session expires. An `httpOnly` cookie session would be stronger against
  XSS.
- **TOTP secrets are not encrypted at rest.**

## Simplified on purpose (per the spec)

- **FR3 tiering** is a manual MRM Committee decision with a mandatory
  logged rationale, not a scoring formula: the SRS gives no criteria a
  formula could honestly encode.
- **FR5 documents** use an append-only version history (who uploaded what,
  when), not diffing or rollback.
- **FR6/FR7 thresholds:** only PSI has a system-wide default (0.2, a common
  rule of thumb, changeable by an Admin). AUC, Gini, KS and backtest alert
  only once the MRM Committee sets a threshold for a model. Values are
  placeholders pending real calibration, not regulatory figures.
- **FR11 regulatory mapping** is a static, hand-seeded, illustrative table
  with no invented clause numbers, labelled as unverified. Changing it is a
  code change, on purpose.
- **FR12 notifications are in-app only.** No email, SMS or chat delivery.
- **FR10 reports** have a fixed layout: no charts, branding or templates.

## Smaller gaps

- **No virus scanning of uploads.** Uploads are limited by type and size
  (10 MB) and filenames are sanitised, but file contents are not scanned.
- **The audit hash chain cannot detect removal of the newest entries**, and
  a database owner could disable the append-only triggers. The chain and
  triggers make tampering visible or difficult, not impossible.
- **Broad read access.** Every signed-in user can read all models and the
  audit log; write actions are what the roles restrict.
- **No pagination controls on the Models, Findings and Dashboard pages.**
  The API paginates every list (default 100, maximum 500 rows) and the
  Audit log page pages through results, but the other pages request one
  large page (up to 500 rows). Fine at demo scale; a real portfolio would
  need a *Load more* control.
- **No multi-tenancy** (one organisation only) and **no translations**
  (English only).
- **Uploaded documents on Render's free plan are lost on redeploy**
  (database data is kept), because the free plan has no persistent disk.

## Closed since the first version

Listed so the history stays honest: the first version of this file said
these were missing, and they now exist.

| Was listed as missing | Now |
|---|---|
| MFA | Optional TOTP two-factor with recovery codes (`app/core/mfa.py`) |
| Containerisation | `backend/Dockerfile`, `frontend/Dockerfile`, full `docker-compose.yml` |
| CI/CD | GitHub Actions on every push and PR; Render Blueprint deployment |
| HTTPS / HSTS | HTTPS on Render; HSTS sent when the request arrived over HTTPS |
| Hash-chained audit log | `prev_hash`/`entry_hash` on every entry, `scripts/verify_audit_chain.py` |
| Rate limit only in memory, single worker | Stored in PostgreSQL, shared across worker processes |
| JWT secret with a weak default | No default; at least 32 characters; the example placeholder is refused |
| No UI for notifications, admin and reports | Notification menu, Admin page, Reports page |
| No search, filter or "assigned to me" | Database-driven search, filters and sorting on Models; status, model and "only mine" filters on Findings |
| No UI for creating findings | Findings can be raised and moved through their statuses from the UI |
| No confirmation before workflow actions | Every workflow action opens a confirmation dialog |
| No front-end tests | 35 component tests (Vitest), 36 end-to-end browser flows (Playwright) |
| No accessibility audit | axe-core audit of 14 pages (0 violations) and a responsive sweep at three widths; Lighthouse Accessibility 100 |
| Large chart-library bundle | Charts are plain SVG; no chart library in the bundle |
