# Initial development results — 2026-12-10

Source plan: `/Users/lattis/.t3/scratch/2026-12-10-to-minimize-token-usage-i-1deb4803/docs/development-plan.md`.
Baseline: `bd26459`. Work performed in `/Users/lattis/loopscout` on macOS.

## Share links and ownership

Problem: API share links always used browser paths even when the frontend used hash routing.
Chosen design: validated `PUBLIC_ROUTER_MODE=browser|hash`, defaulting to browser.
This preserves existing URLs and supports the frontend's existing router selection without
changing its routes. API and frontend configuration must agree; automatic inference would
hide deployment mismatches. `PUBLIC_WEB_URL` specifies the frontend origin/base path.

Observed: 17 API tests pass (baseline: 13), covering both router modes with configured
and request-derived origins, public route/GPX revocation, and private list/read/update/
delete/share/revoke/GPX isolation. Ownership is enforced by querying route ID and user ID
together. In a disposable source copy, removing the user predicate caused all four
lifecycle cases to fail. The working checkout retained the ownership check.

## Repeatable verification

Added separate GitHub Actions API and web jobs. Imported npm resolutions to a pnpm
lockfile and pinned pnpm 11.11.0. All 301 npm package/version resolutions were retained;
`web/package-lock.json` remains unchanged. Only esbuild's install script is allowed.
Root scripts and README now use pnpm. CI uses Python 3.11 and Node 24.

Observed locally: frozen pnpm install, 5 frontend tests, production build, 17 API tests,
Ruff, and whitespace checks passed. API checks used the existing Python 3.14 virtualenv
at `/Users/lattis/Dev/loopscout/api/.venv` with `PYTHONPATH` pointed at this checkout and
a separate temporary SQLite database. The existing Starlette/httpx deprecation warning
remains. Python dependencies are not yet locked; the CI Python version was not tested
locally. Hosted CI has not run, so the workflow itself is not verified.

## Remaining acceptance work

No deployment, migration, secret change, commit, or push was performed. Tests use mock
routing and an overridden second identity: these do not establish real JWT validation,
live provider quality, browser journeys, or saved-route persistence across deployment.
The plan's remaining deployment/account, verification, evaluation, and resource-bound
work is pending. Infrastructure, migrations, and secret configuration still require review.
