# Development history

How ModelGuard was built, taken from the repository's own git history
(`git log --all`). Authors are given by their GitHub account, exactly as
the commits record them. Implementation rubric part D (version control and
team collaboration).

## Working method

- **One shared repository** on GitHub
  (`imann128/Web-Engineering-Project`), default branch `main`.
- **Feature branches and pull requests.** Each piece of work was done on
  its own branch (`feature/...` or `docs/...`) and merged into `main`
  through a pull request. Since the first four foundation commits, every
  change on `main` has arrived through a PR (the one exception is the
  revert `398ce5f`).
- **Continuous integration on every PR.** GitHub Actions runs the back-end
  tests against PostgreSQL, front-end lint, tests and build, and both
  Docker builds (`.github/workflows/ci.yml`, added in `c1d16a5`). A PR shows
  green checks before it is merged.
- **Small, described commits.** Commit messages say what changed and why
  (e.g. "Harden metrics, findings and reports API: 404s, input validation,
  PDF and filename fixes").

## Timeline

### Phase 1: platform foundation (28 September 2026), `iman128`

| Commit | Change | Size |
|---|---|---|
| `62bb649` | Initial commit: the ModelGuard platform (FastAPI back end, React front end, PostgreSQL schema and migrations, tests) | 167 files |
| `c1d16a5` | CI pipeline: back-end tests, front-end build, Docker image builds | 1 file |
| `28338eb` | FR9 audit-log hash chaining (`prev_hash` / `entry_hash`) | 5 files |
| `89b3990` | Automated front-end test suite (Vitest + React Testing Library) | 12 files |

### Phase 2: feature branches and pull requests (17 December 2026)

| PR | Branch | Author (commits) | What it added | Merged by |
|---|---|---|---|---|
| #1 | `feature/backend-core-security` | `iman128` (`c628b3b`, `76b6b36`) | Hardened configuration, authentication, workflow rules and uploads; audit-log and user directory API; Docker, CI and Render setup; request schemas for workflow routes | `Iman` |
| #2 | `feature/contact-and-model-edit` | `lnasir23` (`fd39c01`) | Public contact-request form stored in the database; model editing | `Iman` |
| #3 | `docs/readme` | `lnasir23` (`c7d4ab4`) | README update. Merged, then reverted in `398ce5f` | `Iman` |
| #4 | `feature/frontend` | `laiban523` (`151b914`, `d1e53af`) | New front end: layouts, dashboard, public pages, styles; remaining pages, auth, end-to-end and accessibility scripts, tests | `Iman` |
| #5 | `docs/readme-screenshots` | `laiban523` (`c917e8e`) | README rewrite with screenshots | `Iman` |
| #6 | `feature/metrics-reports-api` | `Ailya-Shah` (`38193ef`) | Metrics, findings and reports API hardening: 404s for unknown models, validation (blank text, unknown assignee, NaN/Infinity), PDF markup crash fix, safe download filenames, database count for open findings | `AilyA` |
| #7 | `feature/frontend` (third commit) | `Ailya-Shah` (`818149a`) | Tests for `MetricChart` (10) and `ReportsPage` (10); report download errors show the server's message; chart screen-reader summary | `AilyA` |
| #8 | `feature/testing-and-docs` | `Ailya-Shah` | Missing `GET /api/findings` endpoint (Dashboard and Findings page fix), audit-logged report exports, Excel formula-injection fix, 17 back-end tests, accessibility audit script repaired and widened, landmark fix, this document and `docs/web-engineering/` | pending review by Laiba |

## Commits per account

Counted from `git log` on `main` (merge commits excluded). Line counts are
from `git show --shortstat` and include generated and moved files, so they
show where work happened, not how much effort it took.

| GitHub account | Commits | Main areas |
|---|---|---|
| `iman128` | 7 (incl. the revert of PR #3) | Initial platform, CI, audit hash chain, front-end test suite, back-end security hardening, deployment setup |
| `laiban523` | 3 | New front end (all pages, layouts, styles), end-to-end and accessibility scripts, README and screenshots |
| `lnasir23` | 2 | Contact requests, model editing, README update |
| `Ailya-Shah` | 2 so far (+ PR #8) | Metrics/findings/reports API, front-end tests for charts and reports, findings tracker endpoint, testing and documentation |

## Contribution table

The group fills this in and checks it against the tables above before
submission: the rubric marks it on being specific and consistent with the
commit history. Every member must have contributed to both the front end
and the server side.

| Member | GitHub account | Front-end work | Server-side work | Other (tests, docs, deployment) |
|---|---|---|---|---|
| Iman | `iman128` | | | |
| Laiba | `laiban523` | | | |
| | `lnasir23` | | | |
| Ailya | `Ailya-Shah` | `MetricChart` and `ReportsPage` fixes and tests (PR #7); search landmark accessibility fix (PR #8) | Metrics, findings and reports API (PR #6); `GET /api/findings`, audit-logged exports, Excel injection fix (PR #8) | 17 back-end tests, e2e and accessibility runs, `docs/web-engineering/` evidence pack, `scope-cuts.md` update (PR #8) |
