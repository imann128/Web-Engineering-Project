# CS344 Web Engineering: evidence pack

Where to find the evidence for each part of the CS344 rubric (project
details and rubrics document, section 10). Everything here describes the
code as it is in this repository and was checked against it on
17 December 2026.

## Final Presentation (30 marks)

| Rubric part | Marks | Document |
|---|---|---|
| A. Deployment | 4 | [deployment.md](deployment.md) |
| B. Architecture and protocols: diagram, HTTP methods and status codes with real examples, request lifecycle | 6 | [architecture-and-protocols.md](architecture-and-protocols.md) |
| C. Security: measures applied and the threat each addresses | 5 | [security.md](security.md) |
| D. Performance and accessibility: audit and improvements with before/after | 4 | [performance-accessibility.md](performance-accessibility.md) |
| E. Testing: test table per SRS requirement, bugs found and fixed | 5 | [testing.md](testing.md) |
| F. Live demo | 6 | Demo accounts and flows: the README's *Running* section; the e2e flows T1–T36 in [testing.md](testing.md) follow the main user journeys in order |

## Implementation (30 marks)

| Rubric part | Where |
|---|---|
| A. Review and refine: SRS mapping, omitted requirements | [testing.md](testing.md) (requirement coverage), [../scope-cuts.md](../scope-cuts.md) (what is not built, and why) |
| B. Front end: four or more pages, responsive, accessible | 14 pages audited in [performance-accessibility.md](performance-accessibility.md); e2e T1, T34, T35, T36 |
| C. Dynamic functionality: server-side features, database, validation | Every FR in [testing.md](testing.md); validation examples in [architecture-and-protocols.md](architecture-and-protocols.md) |
| D. Version control and collaboration | [../development-history.md](../development-history.md) (branches, pull requests, commits per member) |
| E. Report | Built from this pack and the README |

## Rubric minimum requirements, checked

| Requirement | Status |
|---|---|
| At least four pages including Home | 5 public pages (Home, Platform, About, Contact, Sign in) and 9 signed-in pages (Dashboard, Models, Model detail, Findings, Reports, Audit log, Regulatory, Security, Admin) |
| Responsive on mobile, tablet and desktop | `npm run e2e:a11y`: all 14 pages at 1440, 768 and 390 px, 42 checks, no horizontal overflow, no console errors, no WCAG A/AA violations (17 Dec 2026); e2e T34 |
| Semantic HTML5, external CSS, JavaScript, consistent navigation | One stylesheet (`frontend/src/styles/modelguard.css`), shared layouts (`PublicLayout`, `AppLayout`) |
| Basic accessibility | Lighthouse Accessibility 100; axe-core 0 violations on 14 pages |
| At least two dynamic features with a server and database | Registration and login, the contact form stored in the database, CRUD on models and findings, database-driven search, filtering and sorting, an admin page, plus the validation workflow, monitoring and reports |
| Server-side validation and sensible error messages | [architecture-and-protocols.md](architecture-and-protocols.md) examples 3, 4 and 6 |
| Shared Git repository with commits from every member | [../development-history.md](../development-history.md) |
| README with setup and run instructions | [../../README.md](../../README.md) |
| No secrets committed | [security.md](security.md), measure 11 |
