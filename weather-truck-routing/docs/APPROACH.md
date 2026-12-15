# Design decisions & trade-offs

This doc covers the judgment calls the brief left open, and why I made them
the way I did. Useful context for the Loom walkthrough too.

## Why Django REST Framework + plain function-based views

The whole task is really one endpoint doing a multi-step pipeline (geocode →
route → weather → risk → recommend). DRF's `@api_view` decorator gives JSON
parsing/rendering and clean error responses without the ceremony of
class-based viewsets or a router for what is, in practice, a single POST
endpoint plus a read-only re-fetch. The pipeline logic itself lives in
`routeplanner/services/`, not in the view — each stage (`geocode.py`,
`routing.py`, `weather.py`, `risk.py`, `checkpoints.py`, `heatmap.py`) is a
small, independently testable module with no Django dependencies beyond
`settings`. That's also why `risk.py` has 10 unit tests on its own: it's the
part being graded most heavily (40% "routing, weather, risk & recommendation
logic"), so it needed to be the most nailed-down and provably correct piece,
independent of whether any external API is reachable.

## Why free/keyless APIs (OSRM, Nominatim, Open-Meteo)

The brief explicitly allows third-party routing/geocoding/weather APIs and
says not to worry about building a routing engine. I chose providers that
need **zero setup** — no API key, no billing account, no sign-up — so that
anyone grading this can `git clone` and run it immediately, and so the
hosted demo doesn't depend on a secret that could expire or get rate-limited
by someone else's usage. The trade-off: these are public demo servers not
meant for production load. I call this out explicitly in the README's "Known
Limitations" and designed `services/routing.py` / `services/geocode.py` /
`services/weather.py` as thin, swappable wrappers for exactly this reason —
switching to Google Routes or a commercial weather API later is a one-file
change, not a rewrite.

## Batching the weather lookups

This was the single most important performance decision. A naive
implementation would fetch weather once per checkpoint per route (so for 3
routes × ~8 checkpoints, that's 24+ separate HTTP calls) plus more calls for
the heatmap grid. Open-Meteo accepts comma-separated lat/lon lists and
returns one forecast series per point in a single response. So the backend:

1. First computes *where* every checkpoint of every route will be, and where
   every heatmap grid point is.
2. De-duplicates those points (checkpoints are often shared or very close
   across route alternatives).
3. Fires **one** Open-Meteo request for the whole batch, requesting
   `forecast_days=16` (Open-Meteo's max) so the same response covers both
   near-term checkpoint ETAs and the full 0–48h heatmap window.

This is why the UI feels responsive even though it's comparing 3 full routes
plus a 36-point weather grid — it's bounded by 3 outbound HTTP calls total
(geocode ×1 batched... actually geocode is 2 calls, one per place, since
Nominatim doesn't batch; routing is 1 call with `alternatives=true`; weather
is 1 call), not by the number of data points.

## Why checkpoint ETAs matter (and how they're computed)

The brief specifically says to sample weather "using the truck's estimated
arrival time at each checkpoint" — not the forecast for right now. OSRM
returns per-leg `annotation.duration`, the time for each tiny segment of the
route geometry. I turn that into a cumulative time-vs-distance curve for
each route, then for any checkpoint distance (10/25/50 mi, etc.) I linearly
interpolate both position (lat/lon) and elapsed time between the two nearest
geometry points. That elapsed time is added to the departure time to get the
checkpoint's ETA, and that ETA is what's used to look up the matching hour
in the point's pre-fetched hourly forecast — not "now."

## Why the heatmap samples a corridor, not a bounding box

A plain lat/lon grid over the trip's bounding box wastes points in corners
far from the actual road (imagine a route from Chicago to Nashville — a
bounding-box grid would spend a third of its points over Lake Michigan or
rural Illinois nowhere near I-65). Instead, `heatmap.py` walks along the
recommended route's own geometry and samples perpendicular offsets at each
point, so every heatmap cell represents a place within ~15 miles of the
actual corridor the truck will drive through.

## Sampling interval ambiguity

The brief gives three intervals (10/25/50 mi) without saying which applies
when. I made route length the deciding factor (documented in the README) —
it's the simplest rule that satisfies the obvious intent (don't under-sample
a short trip, don't over-sample — and blow up the weather batch size — on a
cross-country haul).

## Recommendation ranking: adding a 0th criterion

The brief's 4-step tiebreak (fewest Severe → fewest High → lowest average
risk → shortest time) doesn't mention No-Travel miles at all, but No Travel
is a stricter category than Severe in the risk table itself. I added "fewest
No-Travel miles" as a criterion ranked *above* Severe, since a route with a
closed/impassable segment should never be recommended over one without,
regardless of how the rest of its stats compare. This is called out
explicitly in the README so it reads as a deliberate decision, not an
oversight of the brief.

## Frontend architecture

- `riskScale.js` is the single source of truth for risk colors/labels on the
  frontend, mirroring `risk.py`'s `RiskLevel` enum on the backend. Every
  component (route cards, checkpoint table, map markers, heatmap, legend)
  imports from it, so the color-to-meaning mapping can't drift between
  components.
- The map's hour slider doesn't trigger any new network requests — all 49
  hours (0–48h) of weather for every heatmap point were already fetched in
  the initial `POST /api/plan-route/` response, so dragging the slider is
  pure client-side re-indexing and stays smooth.
- Selecting a different route re-fits the map bounds to that route's
  geometry and swaps the checkpoint table below the map, without refetching
  anything from the backend.
