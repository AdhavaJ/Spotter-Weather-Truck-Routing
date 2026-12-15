# Loom walkthrough script (aim for 6–8 minutes)

Record your screen with this app running locally (or the hosted version).
Talk through it in your own words — this is a script to hit the right
beats, not something to read verbatim.

## 1. Intro (30s)
"This is RoadAhead, a weather-aware route planner for truck drivers. It's a
React frontend talking to a Django REST API. I'll walk through a real trip,
then show the code behind the risk logic."

## 2. Live demo (2.5 min)
- Open the app. Enter a real origin/destination (e.g. Chicago, IL →
  Indianapolis, IN), a departure time, and a load weight.
- Submit. While it loads: "The backend is geocoding both places, asking the
  routing API for up to 3 alternative routes, then sampling weather along
  each one at the truck's *estimated arrival time* at each checkpoint — not
  right now."
- Point out the 3 route cards, the recommended badge, and why it's
  recommended (the reasoning list).
- Click between routes — show the map updating, the checkpoint table
  changing.
- Click a checkpoint marker on the map — show the popup with wind/rain/snow
  and risk level.
- Drag the 0–48h heatmap slider — show the corridor colors shifting with the
  forecast. Mention: "This doesn't make any new network calls — all 49 hours
  of forecast for every point on this corridor were fetched in the one
  initial request."

## 3. A risk edge case (1.5 min)
- Re-run with a very heavy load weight (e.g. 45,000 lb) on a route/time
  you know has moderate-to-high wind in the forecast, to show the
  load-escalation rule actually changing a checkpoint's risk level
  (High → Severe, or Severe → No Travel).
- "This is the load-escalation rule from the brief — wind 35–44 mph with a
  load over 40,000 lb escalates to Severe, and 45–54 mph with a load over
  30,000 lb escalates to No Travel."

## 4. Code walkthrough (2.5 min)
- Open `backend/routeplanner/services/risk.py`. Show the risk table
  constants and the load-escalation function. "This is pure, dependency-free
  Python — no Django, no network calls — which is why it's the most heavily
  unit-tested part of the project."
- Open `backend/routeplanner/tests.py`, run `python manage.py test
  routeplanner`, show all tests passing. Mention the boundary tests
  (exactly 25 mph, exactly 55 mph, etc.).
- Open `backend/routeplanner/services/weather.py`. Explain the batching:
  "One HTTP call fetches weather for every checkpoint of every route, plus
  the whole heatmap grid, instead of one call per point."
- Briefly show `views.py`'s `plan_route` to show how the pipeline is wired
  together.

## 5. Wrap-up (30s)
- Mention the GitHub repo link and the hosted URL.
- "README has the full design write-up, including the judgment calls I made
  where the brief left things open — like the sampling interval logic and
  the recommendation tiebreak."

---

**Before recording**, fill in:
- [ ] GitHub repo URL: ___________
- [ ] Hosted app URL: ___________
- [ ] A real trip (origin/destination/date) where the forecast actually
      shows some Moderate/High/Severe risk, so the demo isn't all-green.
