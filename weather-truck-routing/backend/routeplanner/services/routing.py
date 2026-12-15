"""
Route generation via the public OSRM demo server (free, no API key).

OSRM returns, per route, a GeoJSON LineString geometry plus a per-leg
"annotation" giving the distance/duration of each *segment* between
consecutive geometry coordinates (not running totals). We turn that
into cumulative arrays so we can interpolate "where is the truck, and
what time is it, after X miles" for any arbitrary checkpoint distance.

This module intentionally knows nothing about weather or risk -- it
only answers "give me N candidate routes with distance/duration/
geometry/timing", which keeps it swappable for a commercial routing
API (Google Routes, Mapbox Directions, GraphHopper, ORS) later.
"""
import requests
from django.conf import settings

METERS_PER_MILE = 1609.344


class RoutingError(Exception):
    pass


def _cumulative(values):
    """Turn a list of per-segment values into a cumulative (running-total) list of the same length + 1, starting at 0."""
    cum = [0.0]
    for v in values:
        cum.append(cum[-1] + v)
    return cum


def get_routes(origin: dict, destination: dict, max_alternatives: int = 3) -> list:
    """
    origin/destination: {"lat": float, "lon": float}
    Returns a list of up to `max_alternatives` route dicts:
      {
        "geometry": GeoJSON LineString (lon, lat pairs),
        "distance_miles": float,
        "duration_minutes": float,
        "summary": str,                 # major road names, e.g. "I-65 N, I-70 W"
        "cumulative_distance_m": [...], # len == len(geometry coords)
        "cumulative_duration_s": [...], # len == len(geometry coords)
      }
    """
    coords = f"{origin['lon']},{origin['lat']};{destination['lon']},{destination['lat']}"
    url = f"{settings.OSRM_BASE_URL}/route/v1/driving/{coords}"
    params = {
        "alternatives": "true",
        "steps": "true",
        "geometries": "geojson",
        "overview": "full",
        "annotations": "true",
    }

    try:
        resp = requests.get(url, params=params, timeout=20)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise RoutingError(f"Routing service unavailable: {exc}") from exc

    data = resp.json()
    if data.get("code") != "Ok":
        raise RoutingError(f"Routing service returned: {data.get('code')} - {data.get('message', '')}")

    raw_routes = data.get("routes", [])
    if not raw_routes:
        raise RoutingError("No route found between the given origin and destination")

    routes = []
    for raw in raw_routes[:max_alternatives]:
        leg = raw["legs"][0]
        annotation = leg.get("annotation", {})
        seg_distances = annotation.get("distance", [])
        seg_durations = annotation.get("duration", [])
        coordinates = raw["geometry"]["coordinates"]  # [[lon, lat], ...]

        cumulative_distance_m = _cumulative(seg_distances)
        cumulative_duration_s = _cumulative(seg_durations)

        # Defensive: OSRM should give len(coords) == len(seg_distances)+1 when
        # overview=full, but if a server build ever disagrees, fall back to
        # deriving a uniform-speed timing model from the route totals so the
        # app still degrades gracefully instead of crashing.
        if len(cumulative_distance_m) != len(coordinates):
            n = len(coordinates)
            total_d = raw["distance"]
            total_t = raw["duration"]
            cumulative_distance_m = [total_d * i / (n - 1) for i in range(n)]
            cumulative_duration_s = [total_t * i / (n - 1) for i in range(n)]

        step_names = []
        for step in leg.get("steps", []):
            name = step.get("name", "").strip()
            if name and (not step_names or step_names[-1] != name):
                step_names.append(name)
        deduped = list(dict.fromkeys(step_names))
        summary = " -> ".join(deduped[:4]) if deduped else "Route via local and highway roads"

        routes.append(
            {
                "geometry": raw["geometry"],
                "distance_miles": raw["distance"] / METERS_PER_MILE,
                "duration_minutes": raw["duration"] / 60.0,
                "summary": summary,
                "coordinates": coordinates,
                "cumulative_distance_m": cumulative_distance_m,
                "cumulative_duration_s": cumulative_duration_s,
            }
        )

    return routes


def interpolate_at_distance(route: dict, target_distance_miles: float):
    """
    Given a route from get_routes() and a target distance along it,
    return (lat, lon, elapsed_seconds) at that point via linear
    interpolation between the two nearest geometry coordinates.
    """
    target_m = target_distance_miles * METERS_PER_MILE
    cum_d = route["cumulative_distance_m"]
    cum_t = route["cumulative_duration_s"]
    coords = route["coordinates"]
    total_m = cum_d[-1]

    if target_m <= 0:
        lon, lat = coords[0]
        return lat, lon, 0.0
    if target_m >= total_m:
        lon, lat = coords[-1]
        return lat, lon, cum_t[-1]

    # Linear scan is fine: routes have at most a few thousand coordinates.
    for i in range(len(cum_d) - 1):
        if cum_d[i] <= target_m <= cum_d[i + 1]:
            seg_len = cum_d[i + 1] - cum_d[i]
            frac = (target_m - cum_d[i]) / seg_len if seg_len > 0 else 0.0
            lon0, lat0 = coords[i]
            lon1, lat1 = coords[i + 1]
            lat = lat0 + frac * (lat1 - lat0)
            lon = lon0 + frac * (lon1 - lon0)
            elapsed = cum_t[i] + frac * (cum_t[i + 1] - cum_t[i])
            return lat, lon, elapsed

    lon, lat = coords[-1]
    return lat, lon, cum_t[-1]
