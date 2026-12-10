# LoopScout

LoopScout generates practical running and road-cycling loops from a location, target distance, surface preference, and hill preference.

[Open the live application](https://loopscout-blush.vercel.app)

<p align="center">
  <img src="docs/screenshots/planner.png" alt="LoopScout route planner showing three generated running loops" width="900">
</p>

## Highlights

- Start from your current location, search for an address, or place a pin on the map.
- Generate distinct running or road-cycling loops around a target distance.
- Compare distance, elevation, estimated time, and surface composition.
- Save routes, export GPX files, or hand routes off to Google Maps and Apple Maps.
- Use a local demo mode or connect GraphHopper and Supabase for real routing and accounts.

## Screenshots

| Saved route | Sign in |
| --- | --- |
| <img src="docs/screenshots/route-detail.png" alt="Saved LoopScout route details" width="440"> | <img src="docs/screenshots/sign-in.png" alt="LoopScout sign-in screen" width="440"> |

| Route planner | Create account |
| --- | --- |
| <img src="docs/screenshots/planner.png" alt="LoopScout route planner" width="440"> | <img src="docs/screenshots/create-account.png" alt="LoopScout account creation screen" width="440"> |

## Stack

React, TypeScript, Vite, MapLibre, FastAPI, SQLAlchemy, Supabase, and GraphHopper.

## Deployment

The repository includes a Vercel Services configuration for the Vite frontend and FastAPI backend. Deploy from the repository root with `vercel --prod`. The hosted demo uses hash-based client routing, shared demo authentication, and temporary SQLite storage, so saved routes may reset. Set `DATABASE_URL` to persistent PostgreSQL and configure Supabase before treating a deployment as production.

For hash-based frontend routing (`VITE_ROUTER_MODE=hash`), configure the API with
`PUBLIC_ROUTER_MODE=hash` so share links use `/#/shared/<token>`. Both default to
browser routing. Set `PUBLIC_WEB_URL` to the frontend origin when the API uses a
separate origin.

## Run locally

Requirements: Node.js 24, Python 3.11+, and pnpm 11.11.0.

```bash
git clone https://github.com/lthiep/loopscout.git
cd loopscout

cp .env.example api/.env
cp .env.example web/.env.local

python3 -m venv api/.venv
api/.venv/bin/pip install -e 'api[dev]'
pnpm --dir web install --frozen-lockfile
```

Start the API and web app in separate terminals:

```bash
cd api
.venv/bin/uvicorn app.main:app --reload
```

```bash
pnpm dev
```

Open [http://localhost:5173](http://localhost:5173). The default configuration uses demo authentication and mock routes, so it runs without service credentials.

For real route generation, add a GraphHopper API key to `api/.env`. For local Supabase authentication, install Docker and the Supabase CLI, run `supabase start`, then add the local project URL and publishable key to `web/.env.local` and the local Supabase URL to `api/.env`.

## Checks

```bash
pnpm test
pnpm build
api/.venv/bin/pytest api/tests
api/.venv/bin/ruff check api
```

LoopScout is currently an early-stage browser application. GPX export preserves the generated route geometry; map-app links reconstruct navigation from waypoints and may differ slightly.

See [initial development results](docs/development-results.md) for observed checks and remaining acceptance work.
