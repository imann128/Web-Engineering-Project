# SRS requirements: implemented, partial and future work

Mapped against the A01 SRS (section 9.3 functional requirements FR1 to FR13, section 9.4 non-functional requirements NFR1 to NFR8). Status is **Implemented**, **Partial** (part built, the rest listed as future work) or **Future work**. Test IDs refer to the test table in [testing.md](testing.md).

## Functional requirements

| SRS requirement (A01 wording, shortened) | Status | What was built | Why it was selected | Tests |
|---|---|---|---|---|
| FR1 Authenticate users and enforce role-based access for the five roles | Implemented | Email + password login (bcrypt, signed JWT), five roles checked on the server for every route, conflict-of-interest rule, optional TOTP two-factor sign-in | Every other feature depends on knowing who the user is and what they may do | T4, T5, T8, T19, T32, T33 |
| FR2 Create **and edit** model records with owner, purpose, tier, methodology and data lineage | Implemented | Register form; edit dialog for the owner while Submitted or in Challenge (old and new values audited); inventory with database search, filters and sorting | The model record is the core of the product | T6, T7, T9, T22 |
| FR3 Assign and revise a model's risk tier | Implemented | MRM Committee sets Tier 1 to 3 with a required rationale, logged | Decides how strict validation must be; small and well defined | T13 |
| FR4 Track each model through submission, independent review, challenge and sign-off | Implemented | Four-state machine with a permission check per transition; challenge needs a reason; sign-off only from review | The main business process and the highest-risk part of the spec | T10, T11, T12, T14 |
| FR5 Attach documents with version history and changelog | Implemented | Append-only document versions with notes; upload (type and size checked) and download | Validation evidence; shows file handling end to end | T23 |
| FR6 Display PSI, KS, Gini, AUC and backtesting results over time | Implemented | Per-model chart for each metric with its threshold line; metrics are ingested through the API (the SRS assumes they come from the scoring environment) | Core value of a model risk tool | T25 |
| FR7 Alert when a monitored metric breaches a configured threshold | Implemented | Per-model thresholds with a system default for PSI; alerts as in-app notifications, audit entries, dashboard list and red values | Turns monitoring into action | T26, T27, T31 |
| FR8 Log findings, assign an owner, track to remediation | Implemented | Automatic finding on challenge, manual findings, Open / In remediation / Resolved, portfolio tracker with filters | Closes the loop on validation issues | T12, T17 |
| FR9 Immutable log of all significant actions | Implemented | Append-only, hash-chained audit log enforced by database triggers; per-model trail and searchable log page | Accountability is the product's main promise | T15, T18 |
| FR10 Audit-ready reports in PDF and Excel on demand | Implemented | Per-model PDF audit package and portfolio Excel export; every export is logged | Auditors' main deliverable | T16, T28 |
| FR11 Library linking features and controls to relevant **clauses** of SR 11-7, OCC 2011-12 and SS1/23 | Partial | Read-only library linking each control to the relevant guidance at **theme** level, filterable by guidance. Clause numbers are deliberately not shown: the team has not verified them against the source documents, and a wrong citation is worse than none | Context for users; accuracy over completeness | T29 |
| FR12 **Email** and in-app notifications for validation deadlines, drift breaches and findings due | Partial | In-app notifications for every workflow change and every drift breach, with an unread count; the dashboard lists findings due soonest. Email delivery and scheduled "due soon" reminders are future work (they need a mail service and a job scheduler) | Users must learn when they have work | T24 |
| FR13 Admin interface for users, roles and system-wide settings | Implemented | Add users, grant and revoke roles, default PSI threshold, plus the public demo-request inbox | Needed to run the system without database access | T20, T21, T30, T31 |
| Public website (added at the design stage) | Implemented | Home, Platform, About, Contact; demo requests stored in the database | Course minimum of four pages including Home | T1, T2, T3, T34, T36 |

## Non-functional requirements

| SRS requirement | Status | Evidence or reason |
|---|---|---|
| NFR1 Dashboards load within 3 s for up to 500 models; reports within 2 minutes | Implemented at demo scale | `docs/load-test-results.md`; Lighthouse in [performance-accessibility.md](performance-accessibility.md). Not measured at a full 500-model portfolio |
| NFR2 Monitoring refreshes at least daily, configurable per tier | Future work | Needs a job scheduler; metrics are ingested through the API instead |
| NFR3 Clean dashboard style; a new user completes core tasks within 30 minutes without a manual | Implemented | Role-specific task list; disabled actions explain why; `docs/usability-notes.md` |
| NFR4 Several thousand models without degradation | Future work | Not measurable at course scale; list endpoints are paginated and filtered in SQL |
| NFR5 Encryption at rest and in transit, SSO/SAML, MFA for privileged roles, RBAC at the API, access logging | Partial | Built: RBAC on every API route, TOTP MFA (optional for every role, not enforced for privileged roles), audit logging, HTTPS from the hosting platform. Future work: SSO/SAML (needs an identity provider), database encryption at rest, mandatory MFA for privileged roles |
| NFR6 Least privilege by default; configurable data residency | Partial | Least privilege built (users hold only the roles an Admin assigns; the Admin role has no model permissions; Auditor is read-only). Data residency is a hosting decision, future work |
| NFR7 GDPR and SOC 2 alignment; regulator-ready audit trails | Partial | Audit trail built (FR9). GDPR/SOC 2 are audited properties that a student build cannot honestly claim |
| NFR8 99.5% uptime target | Future work | Operational property of a real deployment, stated in the SRS itself as indicative only |
