# Security

Final Presentation, part C. Each measure below names the threat it
addresses, how it works, where it lives in the code, and the automated
test that proves it. Every listed test passes in the current suite (see
`testing.md`).

## Measures applied

| # | Measure | Threat it addresses | How it works | Code | Proof |
|---|---|---|---|---|---|
| 1 | **Password hashing (bcrypt)** | A leaked database exposing everyone's password | Passwords are stored only as salted bcrypt hashes, which are slow to brute-force and unique per user even for the same password. Login always runs one bcrypt check, even for an unknown email, so response time does not reveal which accounts exist | `backend/app/core/security.py`, `backend/app/api/routes/auth.py` (`_DUMMY_HASH`) | `test_mfa.py`, login tests; HTTP example 1 in `architecture-and-protocols.md` |
| 2 | **Server-side access control (JWT + roles)** | A user calling the API directly to do something the UI hides from them | Every route depends on `get_current_user` (verifies the signed, 8-hour JWT) and, where needed, `require_roles(...)`. Workflow rules (an owner cannot validate their own model; only MRM Committee signs off) are checked in the back end, not only by disabling buttons | `backend/app/api/deps.py`, `backend/app/services/workflow.py` | `test_rbac_and_workflow.py` (7 tests), e2e T8 and T19 |
| 3 | **Server-side input validation** | Bad or hostile input crashing the server or corrupting data | Pydantic schemas check types, lengths and required fields on every request body. Business checks return clear `404`/`409`/`422` messages instead of `500` errors: blank findings, unknown assignees, NaN/Infinity in metric data, blank threshold rationale | `backend/app/schemas/`, `backend/app/api/routes/metrics.py` (`_require_finite`), `findings.py` | `test_metrics_findings_reports_hardening.py`, HTTP example 3, e2e T2, T6, T11, T27, T30, T31 |
| 4 | **SQL injection protection** | Input such as `' OR 1=1 --` changing a database query | All queries go through SQLAlchemy with bound parameters; user text is never concatenated into SQL, including the search box (`?q=`) | every route; e.g. `backend/app/api/routes/models.py` | e2e T9 (search runs as a database query) |
| 5 | **XSS protection** | Script injected through a model name, finding or note running in another user's browser | React renders all API data as text and the code never uses `dangerouslySetInnerHTML`. nginx sends a strict Content-Security-Policy (`script-src 'self'`), so even injected markup cannot load or run outside scripts | `frontend/nginx.conf` | Lighthouse Best Practices 100 (`performance-accessibility.md`) |
| 6 | **Output injection protection in exports** | A model named `=HYPERLINK(...)` becoming a live formula in Excel, or `<b>` breaking the PDF | Excel cells holding user text are forced to plain-text type; PDF text is XML-escaped; download filenames are reduced to safe characters | `backend/app/services/reports.py` (`_force_text_cells`, `escape`), `routes/reports.py` (`_safe_filename_part`) | `test_portfolio_summary_stores_formula_like_names_as_text`, `test_audit_package_handles_markup_in_model_name`, `test_audit_package_filename_is_header_safe` |
| 7 | **Rate limiting** | Password guessing and form spam | Login is limited to 20 attempts per minute per IP and per account, two-factor codes to 5 per 5 minutes, the contact form to 5 per 10 minutes per IP. Counts are kept in PostgreSQL, so the limit holds across several server processes. Over the limit: `429` | `backend/app/core/rate_limit.py` | `test_nfr_hardening.py` (6 rate-limit tests), HTTP example 6 |
| 8 | **Two-factor sign-in (TOTP)** | A stolen password alone being enough to sign in | Optional time-based one-time codes with single-use recovery codes. After the password step the user only gets a 5-minute token that works for the code check and nothing else | `backend/app/core/mfa.py`, `routes/auth.py` | `test_mfa.py` (9 tests), e2e T32–T33 |
| 9 | **Tamper-evident audit trail** | Someone quietly rewriting history (who approved a model, when) | Database triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` on the audit log. Each entry also stores a SHA-256 hash of its content plus the previous entry's hash, so editing an old row breaks the chain, which `python -m scripts.verify_audit_chain` detects | `backend/app/db/append_only.sql`, `backend/app/services/audit.py` | `test_audit_log_immutability.py`, `test_hash_chain.py` |
| 10 | **Safe file uploads** | Uploading executables or huge files | Only approved document types (pdf, md, txt, docx, xlsx, csv, png, jpg) up to 10 MB are accepted (`415`/`413` otherwise). Stored filenames keep only safe characters and the last path part, so a name like `../../app/main.py` cannot write outside the model's folder | `backend/app/api/routes/documents.py`, `backend/app/core/storage.py` | e2e T23 (an `.exe` is rejected) |
| 11 | **Secrets kept out of the repository** | Keys or passwords leaking through GitHub | The database URL, JWT key and seed passwords come only from environment variables or a git-ignored `.env`. The app refuses to start with a JWT key shorter than 32 characters or still set to the example placeholder | `backend/app/core/config.py`, `.env.example` files | Checked by reading the repository: no real secret is committed |
| 12 | **Security headers, HTTPS and CORS** | Clickjacking, MIME sniffing, cached sensitive data, other websites calling the API | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on every API response; HSTS when served over HTTPS (Render). CORS only allows the configured front-end origin | `backend/app/main.py` | `test_security_headers_present_on_every_response`, HSTS and CORS tests in `test_nfr_hardening.py` |

## Known limits (stated honestly)

- The JWT is kept in `localStorage`. A successful XSS attack could read it;
  the CSP and React's escaping are what stand in the way. An `httpOnly`
  cookie session would be stronger.
- Tokens cannot be revoked before they expire (8 hours).
- TOTP secrets are not encrypted at rest.
- Uploaded files are not virus-scanned.
- The hash chain cannot detect the newest entries being removed, and a
  database owner could disable the triggers.
- Every signed-in user can read all model records and the audit log (read
  access is broad on purpose so Auditors and Validators see the full
  picture).
