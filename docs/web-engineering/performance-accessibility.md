# Performance and accessibility

Final Presentation, part D (audit with scores, and improvements with
before-and-after results).

## Lighthouse audit

Run on 17 December 2026 with Lighthouse 12, mobile preset (simulated
mid-range phone on a slow 4G connection), headless Chrome, against the
production build (`npm run build`, served by `vite preview`).

| Page | Performance | Accessibility | Best practices | SEO | Largest Contentful Paint | Cumulative Layout Shift |
|---|---|---|---|---|---|---|
| Home `/` | 98 | 100 | 100 | 100 | 2.0 s | 0.037 |
| Contact `/contact` | 94 | 100 | 100 | 100 | 2.5 s | 0 |
| Sign in `/login` | 96 | 100 | 100 | 100 | 2.0 s | 0 |

**What the scores mean**

- **Performance 94–98.** The page's main content appears within 2.0–2.5 s
  even on a throttled phone connection, and nothing jumps around while it
  loads (layout shift close to 0; Google treats below 0.1 as good). This
  comes from a single small JavaScript bundle (about 111 kB gzipped),
  self-hosted fonts and no third-party scripts. Contact is a little slower
  because it renders the full form.
- **Accessibility 100.** Every image has alt text, every form field has a
  label, colour contrast passes, and the page language is set.
- **Best practices 100.** No console errors, no insecure requests, no
  outdated libraries flagged.
- **SEO 100.** Each page has a title and a description, and the text is
  readable on mobile without zooming.

Lighthouse cannot sign in, so the app pages behind the login are covered by
the axe-core audit below, which logs in through the real form.

## Accessibility audit of every page (axe-core)

`npm run audit:a11y` (`frontend/scripts/a11y-audit.mjs`) signs in through
the real form and runs axe-core, the engine behind Lighthouse's
accessibility score, on 14 pages: Home, Platform, About, Contact, Sign in,
Dashboard, Model inventory, Model detail, Findings, Reports, Audit log,
Regulatory, Admin and Security.

| | Violation types across 14 pages |
|---|---|
| Before | 1 (`landmark-unique` on the Model inventory page) |
| After | **0** |

The responsive sweep (`npm run e2e:a11y`, `frontend/e2e/responsive-a11y.mjs`)
visits the same 14 pages at desktop (1440 px), tablet (768 px) and phone
(390 px) widths and checks WCAG 2 A/AA rules, sideways overflow and console
errors: 42 checks, 0 problems, with a screenshot of each.

Other accessibility work checked by the end-to-end tests: a *Skip to
content* link is the first keyboard stop, dialogs take focus and return it
on Escape (T35), the mobile menu works at 390 px with no sideways scrolling
(T34), and every chart has a text summary for screen readers.

## Improvements made, with before and after

### 1. Unique search landmarks (accessibility)

- **Found by:** the axe-core audit above.
- **Problem:** the Model inventory page had two `role="search"` areas (the
  search box in the top bar and the page's own filter bar) with no names.
  A screen-reader user jumping between landmarks heard "search" twice with
  no way to tell which was which.
- **Fix:** named them *Search all models* and *Filter the model inventory*
  (`AppLayout.tsx`, `ModelListPage.tsx`).
- **Before → after:** 1 violation → 0 violations across all 14 pages.

### 2. One database query instead of five (performance)

- **Found by:** the load test (`backend/scripts/load_test.py`,
  `docs/load-test-results.md`).
- **Problem:** `GET /api/models/{id}/drift-thresholds/effective`, which
  every monitoring chart calls, ran one database query per metric type:
  five round trips where one is enough.
- **Fix:** `resolve_effective_thresholds_bulk()` fetches all of a model's
  thresholds in one query.
- **Before → after:** median response time 98.4 ms → 72.5 ms (10
  concurrent clients, 200 requests), in line with the other endpoints.

### 3. Dashboard loads again (reliability, found by testing)

- **Found by:** end-to-end tests T17, T26 and T36.
- **Problem:** the Dashboard and Findings pages called `GET /api/findings`,
  which did not exist. The Dashboard showed an error for every user.
- **Fix:** added the endpoint (filters run in the database).
- **Before → after:** e2e 32/36 → 36/36 passing; `404` console errors
  during the T36 link crawl: present → none (0 `404` responses in the
  server log for the whole run).

## API latency (load test)

From `docs/load-test-results.md`: one Uvicorn process on a development
machine, seeded data. A smoke test, not a capacity plan.

| Scenario | Concurrency | Requests | Throughput | p50 | p95 |
|---|---|---|---|---|---|
| `GET /models` | 10 | 200 | 146.5 req/s | 61 ms | 122 ms |
| `GET /models/{id}/metrics` | 10 | 200 | 120.0 req/s | 76 ms | 146 ms |
| `GET /models/{id}/drift-thresholds/effective` | 10 | 200 | 124.6 req/s | 73 ms | 129 ms |
| `POST /auth/login` | 2 | 10 | 7.1 req/s | 277 ms | 291 ms |

Login is slow on purpose: bcrypt is designed to make each password check
expensive, which is what makes stolen hashes hard to crack.
