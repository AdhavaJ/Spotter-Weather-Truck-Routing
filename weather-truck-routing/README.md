# RoadAhead — Weather-Aware Truck Routing

A full-stack app that helps a truck driver pick the safest route for a trip by
combining real routing data, hourly weather forecasts, and load-weight-aware
risk rules. Built with **Django REST Framework** on the backend and
**React + Leaflet** on the frontend.

> Built as a take-home assignment. See [docs/APPROACH.md](docs/APPROACH.md)
> for the design decisions and trade-offs behind the implementation.

## What it does

1. You enter an origin, destination, departure date/time, and load weight.
2. The backend geocodes both places, asks a routing engine for up to 3
   candidate routes, and samples weather along each route at the truck's
   *estimated arrival time* at each checkpoint (not "now").
3. Each checkpoint is classified Low / Moderate / High / Severe / No Travel
   using the wind/rain/snow thresholds and load-escalation rules below, and
   each route is scored and ranked.
4. The frontend shows all three routes on a map, highlights the recommended
   one, lists every checkpoint with its ETA and risk level, and overlays a
   weather heatmap along the corridor with a 0–48 hour forecast slider.

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Backend | Django + Django REST Framework | Fast to stand up a clean JSON API; easy to unit-test the risk logic in isolation. |
| Frontend | React (Vite) + Leaflet/react-leaflet | Leaflet is free and needs no API key/billing account, unlike Google Maps. |
| Routing | [OSRM](http://project-osrm.org/) public demo server | Free, no key, supports `alternatives=true` for multiple route options out of the box. |
| Geocoding | [Nominatim](https://nominatim.org/) (OpenStreetMap) | Free, no key. |
| Weather | [Open-Meteo](https://open-meteo.com/) | Free, no key, and — critically — accepts **batched** lat/lon requests, so one HTTP call fetches weather for every checkpoint of every route *and* the heatmap grid. |

No API keys are required to run this project. That was a deliberate choice so
anyone can clone and run it immediately.

## Project structure

```
backend/
  truckroute/            Django project settings/urls
  routeplanner/
    services/
      geocode.py         Nominatim wrapper
      routing.py         OSRM wrapper + route interpolation (distance -> lat/lon/ETA)
      weather.py         Open-Meteo wrapper (batched hourly forecasts)
      risk.py            Risk-table + load-escalation classification (pure functions, fully unit tested)
      checkpoints.py      Builds per-route checkpoints + aggregate stats + recommendation ranking
      heatmap.py          Builds the weather corridor grid for the map overlay
    views.py              Orchestrates the pipeline behind POST /api/plan-route/
    tests.py               Unit tests for risk rules, sampling intervals, corridor grid
    test_integration.py     End-to-end test of the whole pipeline with the 3 external APIs mocked
frontend/
  src/
    components/           RouteForm, RouteCard, MapView, CheckpointTable
    riskScale.js           Single source of truth for risk colors/labels
    api.js                  Backend client
docs/
  APPROACH.md              Design decisions, assumptions, and trade-offs
```

## Running locally

### Backend

```bash
cd backend
python -m venv venv && source venv/bin/activate   # optional but recommended
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The API is now at `http://localhost:8000/api/`. No `.env` is required for
local development (see `backend/.env.example` for optional overrides).

### Frontend

```bash
cd frontend
npm install
cp .env.example .env    # defaults to http://localhost:8000/api
npm run dev
```

Open `http://localhost:5173`.

## Testing

```bash
cd backend
python manage.py test routeplanner
```

18 tests cover:
- Every boundary of the wind/rain/snow risk table (e.g. exactly 25 mph,
  exactly 1.00 in/hr rain — the brief states some boundaries as `>` and some
  as inclusive ranges, so the boundary behavior is tested explicitly).
- All three load-escalation rules, including that they only *escalate* risk
  and never downgrade a worse weather-driven classification.
- The sample-interval selection logic (10/25/50 mi).
- A full end-to-end run of `POST /api/plan-route/` with Nominatim, OSRM, and
  Open-Meteo mocked using response shapes copied from their real documented
  formats — this exercises the entire pipeline (geocode → route → batched
  weather fetch → per-checkpoint risk → recommendation → heatmap →
  persistence) without needing live network access, so it runs the same in
  CI as on a laptop.

The pipeline was also exercised against the **live** Nominatim/OSRM/Open-Meteo
APIs during development (see `docs/APPROACH.md`).

## Risk & recommendation logic

### Classification

Each checkpoint's wind, rain, and snow readings are each classified
independently against the table in the brief, and the **worst of the three**
becomes the checkpoint's weather-only risk level. Load-weight rules are then
applied on top, and can only *escalate* risk, never reduce it:

- Wind ≥ 55 mph → **No Travel**, regardless of load.
- Wind 45–54 mph **and** load > 30,000 lb → escalate to **No Travel**.
- Wind 35–44 mph **and** load > 40,000 lb → escalate to **Severe**.

### Sampling interval

The brief specifies checkpoints every "10 / 25 / 50 miles" without pinning
down which applies when, so the interval is chosen by route length:

| Route length | Interval |
|---|---|
| < 100 mi | every 10 mi |
| 100–300 mi | every 25 mi |
| > 300 mi | every 50 mi |

This keeps short local routes finely sampled while keeping a cross-country
haul's checkpoint count (and the batched weather request size) reasonable.

### Recommendation ranking

Routes are ranked best-first by:

1. Fewest **No-Travel** miles *(added ahead of the brief's own 4 criteria —
   a route with any impassable segment should never outrank one without,
   whatever its other stats look like)*
2. Fewest **Severe** miles
3. Fewest **High** miles
4. Lowest average risk score
5. Shortest travel time

## Deployment

- **Backend** → Render (`render.yaml` included; Postgres via `DATABASE_URL`,
  static files via WhiteNoise, so no separate static host is needed).
- **Frontend** → Vercel (`frontend/vercel.json` included) or Netlify — point
  `VITE_API_BASE_URL` at the deployed backend's `/api`.

Both are free-tier friendly and require no cloud credit card for the APIs
this project calls (Nominatim/OSRM/Open-Meteo are all keyless).

## Known limitations

- The public OSRM/Nominatim demo servers are rate-limited and not meant for
  heavy production traffic; a production deployment would swap in a
  self-hosted OSRM instance or a commercial routing API (the `routing.py`
  module is written as a drop-in-replaceable boundary for exactly this).
- Checkpoint risk aggregates (e.g. "50 miles of Severe risk") treat each
  checkpoint as representative of the mileage interval leading up to it —
  an approximation, not a continuous integral over the route.
- Open-Meteo's forecast horizon is 16 days; a departure further out than that
  falls back to a "forecast unavailable" (treated as Low risk for ranking
  purposes, and flagged as such in the checkpoint's `reasons`).
