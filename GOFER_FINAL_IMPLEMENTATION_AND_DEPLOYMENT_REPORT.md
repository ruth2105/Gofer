# Gofer production restoration status

## Status

**Not deployed.** The existing Vercel and Render services were not changed in their dashboards, no code was pushed, and no production database writes or migrations were performed. Deployment and database-level acceptance tests remain blocked on account access and backup/migration verification.

## Findings

### Vercel

- `https://gofere.vercel.app/` returns HTTP 404 with `DEPLOYMENT_NOT_FOUND`.
- `https://gofergxam.vercel.app/` returns HTTP 200 for the homepage and the scholarships, jobs, and internships HTML routes.
- The existing Vercel project was found connected to `ruth2105/gofer_gxam` on `main`, not `ruth2105/Gofere` on `master`.
- The existing project has no `API_PROXY_TARGET`. The frontend proxy falls back to localhost; `https://gofergxam.vercel.app/api/v1/scholarships/` returns HTTP 404 with `DNS_HOSTNAME_RESOLVED_PRIVATE`.
- The GitHub App needs the repository access verification flow completed before the existing project can be reconnected. No project, domain, or environment-variable settings were changed.

### Render backend and preview

- Live backend results: `/api/v1/health/` HTTP 404; `/api/v1/schema/` HTTP 200; `/api/v1/scholarships/` HTTP 200 with `count: 0`; `/api/v1/opportunities/` HTTP 200 with `count: 0`.
- The Render preview's `/` request timed out during verification; `/jobs/` and `/internships/` returned HTTP 404; `/scholarships/` returned HTTP 200.
- A CORS preflight from `https://gofergxam.vercel.app` returned HTTP 200 without `Access-Control-Allow-Origin`. The old `https://gofere.vercel.app` origin is allowed. The Render Blueprint now includes the active `gofergxam` origin in its local CORS/CSRF configuration, but this change has not been applied to Render.
- The local backend URL configuration includes `/api/v1/health/`, but the live endpoint returns 404. The Render deployment SHA and runtime logs were not accessible, so the exact cause of that discrepancy is unconfirmed.
- The previously reported scholarship HTTP 500 was not reproducible during the latest checks. No runtime traceback was available, so its historical cause is unconfirmed.
- Public API results are currently empty. This does **not** prove the database is empty. Exact database totals, publication/open/expired/source-blocked counts, backup status, and applied migrations could not be verified without Render access.

## Local changes made

- Restricted public scholarships to records with current, matching verified-source evidence and added regression tests.
- Replaced the scholarship diagnostic with read-only aggregate counts.
- Disabled legacy scholarship-fix utilities that could publish records, change deadlines, or mark sources verified.
- Renamed database-dependent manual checks so Django test discovery does not execute them as tests.
- Replaced unsafe scholarship-fix guides with safety notices.
- Added `https://gofergxam.vercel.app` to the Render Blueprint CORS/CSRF allowlists and set it as the frontend URL.

No scholarship records, user records, deadlines, or source-verification state were changed.

## Validation

- Passed: frontend lint, TypeScript check, auth-route tests (5/5), and production build.
- Passed: Django system check, migration drift check (no model changes), focused scholarship/safety tests (4), Python compilation, and disabled-command safety check.
- Full Django suite: 301 tests, 1 error, 1 skipped. The remaining error is a test using `JSONField__contains`, which is unsupported by the suite's SQLite configuration; PostgreSQL execution was not performed.
- `git diff --check` passed.

## Revision and deployment

- Latest verified `origin/master` revision: `227e2bb12798d7b3d4dc7a4613468047eade23b0`.
- Vercel deployed SHA: **unconfirmed**.
- Render backend and preview deployed SHAs: **unconfirmed**.
- Local changes remain uncommitted and unpushed. In particular, `render.yaml` starts the backend with migrations; Render backup availability and migration state must be verified before pushing or triggering a deployment.

## Required account actions

1. Complete GitHub's email verification for the existing Vercel GitHub App and grant it access to only `ruth2105/Gofere`.
2. Sign in to the existing Render dashboard in the shared browser. Do not send credentials in chat.

After access is available, inspect Render logs, deployed revisions, migration state, and a recoverable backup before any deployment. Then reconnect the existing Vercel project, configure its production API proxy target, apply the Render origin settings, deploy, and rerun the live acceptance tests.
