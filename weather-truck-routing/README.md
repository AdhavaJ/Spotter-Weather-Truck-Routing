# Roadwise — Weather-aware truck routing

A full-stack route planning app that compares driving routes using forecast weather, estimated arrival times, truck load weight, and an explainable safety-first score.

## Features

- Search origin and destination with OpenStreetMap Nominatim.
- Request up to three driving alternatives from the public OSRM demo service (the provider may return fewer).
- Forecast checkpoint weather at 10, 25, or 50 mile intervals, using ETA along each route.
- Classify wind, rain, and snow risk and apply the requested load-based wind escalations.
- Rank candidates by no-travel miles, severe miles, high-risk miles, average risk, then driving time.
- Compare route summaries, see checkpoint ETAs and risk, and inspect the selected route on a Leaflet map.
- Explore a 0–48 hour forecast overlay along the selected corridor.

## Run locally

Requirements: Python 3.10+ and Node.js 18+.

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
python manage.py runserver
```

In a second terminal:

```sh
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open the Vite URL (normally http://localhost:5173). No API keys are needed. The browser calls the Django API, which contacts Nominatim, OSRM, and Open-Meteo.

## API

`POST /api/plan-route/`

```json
{
  "origin": "Chicago, IL",
  "destination": "Indianapolis, IN",
  "departure_time": "2027-01-10T14:00:00Z",
  "load_weight_lb": 38000,
  "checkpoint_spacing_miles": 25
}
```

Spacing accepts 10, 25, or 50. `GET /api/health/` is the health check. Invalid inputs return 400; upstream service failures return 502 with an actionable error.

## Risk rules

Wind: `<25` low, `25–34` moderate, `35–44` high, `45–54` severe, `≥55 mph` no travel. Rain: `<0.10` low, `0.10–0.25` moderate, `>0.25–0.50` high, `>0.50–1.00` severe, `>1.00 in/hr` no travel. Snow uses the same bands at `<0.5`, `0.5–1`, `>1–2`, `>2–3`, and `>3 in/hr`. At exact shared boundaries the lower band includes its upper limit, except the first threshold (where `<` is explicitly specified).

Load adjustments: wind ≥55 mph is always no travel; wind 45–54 mph with a load above 30,000 lb is no travel; wind 35–44 mph with a load above 40,000 lb is severe. The checkpoint's overall risk is the highest of wind, rain, and snow after escalation.

## Architecture

- `backend/routeplanner/services/providers.py`: geocoding, route retrieval, distance sampling, batched weather lookups, ETA-hour selection.
- `backend/routeplanner/services/risk.py`: deterministic classification and load rules.
- `backend/routeplanner/views.py`: validation, route orchestration, summaries, recommendation, and heatmap payload.
- `frontend/src/App.jsx`: trip form, route comparison, Leaflet map, checkpoint table, and forecast slider.

OSRM route alternatives and free forecast services are best-effort public endpoints. They may throttle requests or return fewer than three viable alternatives. Public Nominatim usage requires a descriptive User-Agent, visible attribution, no autocomplete, and a maximum of one request per second; use caching and remain able to switch geocoders. Check the providers' current usage policies before operating at production scale. Weather beyond the provider's available forecast horizon is marked unavailable in the heatmap.

## Deploy

### Backend (Render / Railway)

Deploy `backend` as a Python web service. Build/install command: `pip install -r requirements.txt`; start command: `gunicorn truckroute.wsgi:application --bind 0.0.0.0:$PORT`. Set `DJANGO_SECRET_KEY`, `DEBUG=false`, `ALLOWED_HOSTS` to the deployed hostname, and `CORS_ALLOWED_ORIGINS` to the frontend URL. Configure health check `/api/health/`.

### Frontend (Vercel / Netlify)

Deploy `frontend` as a Vite app. Build command `npm run build`, output directory `dist`. Set `VITE_API_BASE_URL` to the deployed Django API base ending in `/api` (for example `https://your-api.example.com/api`).

## Verification

From `backend`: `python manage.py test routeplanner` and `python manage.py check`. From `frontend`: `npm run build`.

## Loom walkthrough outline (5–10 minutes)

1. Show the trip inputs, load weight, and checkpoint spacing.
2. Plan a sample trip and explain the recommendation criteria.
3. Compare route distance, time, and risk summaries.
4. Select an alternate and inspect the map, checkpoint popups, and ETAs.
5. Move the 0–48 hour slider and explain corridor forecast colors.
6. Briefly show risk rules and the backend/frontend project layout.
