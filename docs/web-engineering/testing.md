# Testing

Final Presentation, part E. Three layers of tests, all run on
17 December 2026; back-end and component tests rerun on 20 December:

| Layer | Tool | Tests | Result | How to run |
|---|---|---|---|---|
| Back-end unit and API tests | pytest, against a real PostgreSQL database | 148 | 148 passed | `cd backend && pytest` |
| Front-end component tests | Vitest + React Testing Library | 35 | 35 passed | `cd frontend && npm test` |
| End-to-end browser flows (T1–T36) | Playwright driving Chrome against the built app and a live API | 36 | 36 passed | see the README's *Testing* section |

The back-end and front-end suites also run on every push and pull request
in GitHub Actions (`.github/workflows/ci.yml`), together with lint, the
TypeScript build and both Docker image builds.

## Requirement coverage

Every implemented SRS requirement is covered by at least one end-to-end
flow and by automated back-end tests.

| Requirement | End-to-end flows | Back-end test files |
|---|---|---|
| FR1 Authentication and RBAC | T4, T5, T8, T19, T32, T33 | `test_rbac_and_workflow.py`, `test_mfa.py` |
| FR2 Model registration and inventory | T6, T7, T9, T22 | `test_nfr_hardening.py` (pagination); search is covered end to end (T9) only |
| FR3 Tiering with rationale | T13 | `test_rbac_and_workflow.py::test_tier_change_requires_rationale` |
| FR4 Validation workflow state machine | T8, T10, T11, T12, T14 | `test_rbac_and_workflow.py` |
| FR5 Documents with version history | T23 | `test_findings_and_documents.py` |
| FR6 Monitoring metrics (PSI, KS, AUC, Gini, backtest) | T25 | `test_metrics.py` (18 known-answer tests), `test_metrics_api.py` |
| FR7 Drift thresholds and alerts | T26, T27 | `test_metrics_api.py`, `test_effective_thresholds.py` |
| FR8 Findings tracker | T12, T17 | `test_findings_and_documents.py`, `test_metrics_findings_reports_hardening.py` |
| FR9 Audit trail (append-only, hash chain) | T15, T18, T22 | `test_audit_log_immutability.py`, `test_hash_chain.py` |
| FR10 Reports (PDF, Excel) | T16, T28 | `test_reports.py`, `test_metrics_findings_reports_hardening.py` |
| FR11 Regulatory mapping reference | T29 | `test_regulatory_notifications_admin.py` |
| FR12 In-app notifications | T24 | `test_regulatory_notifications_admin.py` |
| FR13 Admin panel | T20, T21, T30, T31 | `test_regulatory_notifications_admin.py`, `test_nfr_hardening.py` |
| NFR1 Performance | Lighthouse and load test (`performance-accessibility.md`) | `scripts/load_test.py` |
| NFR3 Usability, accessibility, responsive | T1, T34, T35, T36 | `responsive-a11y.mjs`, `scripts/a11y-audit.mjs` |
| NFR5 Two-factor sign-in | T32, T33 | `test_mfa.py` |
| NFR6 Least privilege | T8, T19 | `test_rbac_and_workflow.py` |
| Contact form (public dynamic feature) | T2, T3, T20 | None yet: covered end to end only |

## Test table (end-to-end flows)

Steps are what the Playwright script (`frontend/e2e/flows.mjs`) does in the
browser, the same as a person would. "Actual" is the observed result of the
run on 17 December 2026.

| ID | Requirement | Test steps | Expected result | Actual result | Result |
|---|---|---|---|---|---|
| T1 | NFR3 navigation | Open Home; click Platform, About, Contact, Home in the main menu | Each link opens the right page | Each page opened at its URL | Pass |
| T2 | Contact form validation | Open Contact; click *Send request* with all fields empty | Field errors: "Please enter your name.", consent box error | Both errors shown, nothing stored | Pass |
| T3 | Contact form stored in DB | Fill name, email, organisation, role, message, tick consent; send | Thank-you message; request saved | "Thanks, Ayesha." shown; request later visible to Admin (T20) | Pass |
| T4 | FR1 sign-in errors | Sign in as owner with a wrong password | Inline error, no session | "Invalid email or password." shown | Pass |
| T5 | FR1 protected pages | Signed out, open `/findings` | Redirect to sign-in | Redirected to `/login` | Pass |
| T6 | FR2 server-side validation | As owner, open *Register model*, submit empty form | Server message for the name field | "Model name needs at least 3 characters." | Pass |
| T7 | FR2 create model | Fill name, purpose, methodology; submit | Model stored; detail page opens | Detail page for the new model shown | Pass |
| T8 | FR4/NFR6 separation of duties | Owner opens own model | *Start review* disabled, with the reason | Button disabled: "You own this model, so you cannot validate it." | Pass |
| T22 | FR2 edit model | Edit details; clear methodology and save; then fill and save | Required-field error, then saved change appears in the audit trail | Error shown; new text saved; "changed methodology" in audit tab | Pass |
| T23 | FR5 documents | Upload `payload.exe`; then upload `model_card.md` with a note; download it | `.exe` rejected; markdown stored as a version and downloads with its name | "File type not allowed"; version listed; `model_card.md` downloaded | Pass |
| T9 | FR2 search in database | As validator, type "Liquidity" in inventory search | Request `GET /api/models?q=Liquidity`; new model listed | Query sent to the server; model found | Pass |
| T10 | FR4 start review | Validator clicks *Start review*, confirms | Status Under review | *Raise challenge* now offered | Pass |
| T11 | FR4 challenge needs a reason | Click *Raise challenge*, submit empty; then give a reason | Required-field error, then status Challenge | "This field is required for this action."; status Challenge | Pass |
| T24 | FR12 notification | Owner signs in; opens the bell | Unread notification for the challenge; clicking opens the model | Notification "… moved to challenge" opened the model | Pass |
| T12 | FR8 challenge becomes a finding | Owner opens Findings tab; responds to the challenge | Finding listed; response moves status back to Under review | Finding shown; status Under review | Pass |
| T13 | FR3 tier with rationale | MRM Committee assigns Tier 2 with a rationale | Tier 2 shown | Tier 2 shown | Pass |
| T14 | FR4 sign-off | Committee clicks *Sign off*, confirms | Status Signed off | Status Signed off | Pass |
| T15 | FR9 audit trail | Open Audit trail tab | Every step listed: register, review, challenge, response, tier, sign-off | All six entries present | Pass |
| T16 | FR10/FR9 PDF report logged | Download *Audit package (PDF)*; open Reports | PDF downloads; export listed in Recent exports | PDF downloaded; "Export audit package" listed | Pass (failed before fix B2) |
| T17 | FR8 findings tracker filter | Open Findings; filter status = In remediation | Request with `status=in_remediation`; the responded finding listed | Server query sent; finding listed | Pass (failed before fix B1) |
| T18 | FR9 audit log filter | Open Audit log; filter type = Workflow | Request with `category=workflow`; workflow entries only | Only "Workflow: …" entries | Pass |
| T25 | FR6 monitoring chart | Open Card Fraud Detector; switch PSI, AUC, KS | Charts for PSI and AUC (9 readings); KS empty state | As expected | Pass |
| T26 | FR7 drift alert | PSI tab; then inventory; then dashboard | Drift alert on the model page, red PSI in inventory, model under *Drift alerts* on the dashboard | All three shown | Pass (failed before fix B1) |
| T27 | FR7 model threshold | Committee sets PSI threshold: empty, then 0.35 with a rationale | Validation error, then threshold saved and alert cleared | "Enter a number between 0 and 10."; "Alert above 0.35 (model setting)"; no alert | Pass |
| T28 | FR10 Excel export | Reports → *Export XLSX* | A valid .xlsx file downloads | File starts with the ZIP signature `PK` | Pass |
| T29 | FR11 regulatory reference | Open Regulatory; click a guidance filter | All mappings (≥10) listed; filter narrows the list | Fewer rows after filtering | Pass |
| T19 | NFR6 read-only auditor | Auditor opens inventory and `/admin` | Register disabled; admin page refused | Button disabled; redirected to dashboard | Pass |
| T20 | FR13 contact requests | Admin opens Admin; marks the T3 request handled | Request shown, then marked Handled | As expected | Pass |
| T21 | FR13 roles | Admin toggles Validator role for a user twice | Granted, then revoked | "granted Validator", then "revoked Validator" | Pass |
| T30 | FR13 add user | Admin adds a user with password "short"; then a valid one | Validation error, then user listed | "Use at least 8 characters."; user in table | Pass |
| T31 | FR13 settings | Set default PSI threshold to 5; then 0.2 | Validation error, then saved | "Enter a value above 0 and at most 2."; "Default PSI threshold saved." | Pass |
| T32 | NFR5 turn on two-factor | New user opens Security; scans secret; enters code | Two-factor on, recovery codes shown | "Two-factor authentication is on" | Pass |
| T33 | NFR5 sign in with code | Sign out; sign in; enter 000000, then the real code | Wrong code rejected; real code signs in | "Invalid or expired code."; dashboard opened | Pass |
| T34 | Responsive | 390 px wide phone viewport; open menu; go to About | Menu opens (button says Close), no sideways scroll | As expected, 0 px overflow | Pass |
| T35 | Keyboard accessibility | Press Tab on the inventory; open and close the register dialog with the keyboard | First stop is *Skip to content*; focus moves into the dialog; Escape closes it and focus returns | As expected | Pass |
| T36 | No broken links | Crawl every internal link from 11 starting pages | No "page doesn't exist" page and no console errors | 17 pages crawled, none broken, no errors | Pass (failed before fix B1) |

## Bugs found and fixed

| # | Bug | How it was found | Effect before the fix | Fix | Test that now guards it |
|---|---|---|---|---|---|
| B1 | `GET /api/findings` did not exist, although the new Findings page and Dashboard call it | e2e T17, T26, T36 failed | The Findings tracker was always empty and the **Dashboard showed "Couldn't load the dashboard" for every user** | Added the portfolio-wide endpoint with model, status and "only mine" filters, done in the database, plus model and assignee names | 4 tracker tests in `test_metrics_findings_reports_hardening.py`; T17, T26, T36 |
| B2 | Report exports were never written to the audit log | e2e T16 failed | *Recent exports* on the Reports page stayed empty, though the page says every export is logged | Both export routes write `export_audit_package` / `export_portfolio_summary` entries | `test_report_exports_are_audit_logged`; T16 |
| B3 | Excel formula injection | Checking the README's security claims against the code | A model named `=HYPERLINK("http://evil.example","Click")` became a live, clickable formula in the portfolio export | Cells typed as formulas are forced back to text | `test_portfolio_summary_stores_formula_like_names_as_text` |
| B4 | Audit-package PDF crashed on model names containing markup such as `Credit <b>Score` | Manual test of ReportLab with unusual names | `500` error, no PDF | Model name XML-escaped | `test_audit_package_handles_markup_in_model_name` |
| B5 | Download filename broke on quotes, slashes or non-English text | Probe test | A name such as `ماڈل` raised `UnicodeEncodeError`: `500` | Filename reduced to safe ASCII characters | `test_audit_package_filename_is_header_safe` |
| B6 | Finding with an unknown assignee | Probe test | Database foreign-key error: `500` | `422 "Assigned user not found"` | `test_finding_with_unknown_assignee_is_422_not_500` |
| B7 | NaN drift threshold | Probe test | Database error writing the audit entry: `500` | Explicit `422` with a clear message; NaN/Infinity metric data also rejected explicitly (it was only rejected by accident inside the maths library before, with unclear messages) | `test_drift_threshold_rejects_whitespace_rationale_and_nan`, `test_metric_inputs_reject_nan_and_infinity` |
| B8 | Reopening a resolved finding kept its old `resolved_at` | Code review | An open finding still reported a resolution time | Cleared when the status leaves Resolved | `test_reopening_a_finding_clears_resolved_at` |
| B9 | Unknown model IDs returned an empty list on findings, metrics and threshold lists | Code review | "No data" instead of "this model doesn't exist" | `404 Model not found`, like the other model routes | `test_list_endpoints_return_404_for_unknown_model` |
| B10 | Failed report download always showed the generic message | Front-end test | The server's reason (e.g. "Model not found") was hidden, because error bodies of file downloads arrive as a Blob | The Reports page reads the Blob back as JSON | `ReportsPage.test.tsx` |
| B11 | Chart's screen-reader summary read out raw floats (`0.30000000000000004`) and never mentioned breaches | Front-end test | Confusing summary; breach count only shown in colour | Rounded threshold and announced breach count | `MetricChart.test.tsx` |
| B12 | An admin test failed once the suite grew past 100 users | Full suite run | Flaky test: the user list is paginated (100 per page) | Test asks for the largest page (500) | `test_admin_can_list_and_reassign_roles` |
| B13 | `GET /drift-thresholds/effective` ran one query per metric type (5 instead of 1) | Load test | p50 98.4 ms, slower than similar endpoints | One query for all types (`resolve_effective_thresholds_bulk`); p50 72.5 ms | see `docs/load-test-results.md` |

B1–B3, B12: fixed in `feature/testing-and-docs`. B4–B9: fixed in
`feature/metrics-reports-api` (PR #6). B10–B11: fixed in `feature/frontend`
(PR #7). B13: earlier work, documented in `docs/load-test-results.md`.
