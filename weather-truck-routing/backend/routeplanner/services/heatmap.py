"""
Builds a weather heatmap grid across the travel corridor.

Rather than a plain bounding-box grid (which wastes points off in the
box's corners for a diagonal route), we sample points *along the
recommended route's geometry* and offset them perpendicular to the
direction of travel. This keeps every grid point relevant to the
actual corridor the truck will drive through.

Each grid point's full hourly series (0-48h) comes back from the same
batched Open-Meteo call used for checkpoints, so the frontend's 0-48h
slider needs no further API calls -- it just re-indexes already-fetched
arrays.
"""
import math

from .risk import classify_weather_only

HEATMAP_HOURS = 49  # 0..48 inclusive
LATERAL_OFFSETS_MILES = [-15, 0, 15]  # a 3-lane-wide corridor sample
ALONG_ROUTE_SAMPLES = 12  # points along the route's length


def _destination_point(lat, lon, bearing_deg, distance_miles):
    """Project a point `distance_miles` from (lat, lon) along `bearing_deg`, using a spherical-earth approximation (fine at this precision)."""
    R = 3958.8  # earth radius, miles
    brng = math.radians(bearing_deg)
    lat1 = math.radians(lat)
    lon1 = math.radians(lon)
    d_r = distance_miles / R

    lat2 = math.asin(math.sin(lat1) * math.cos(d_r) + math.cos(lat1) * math.sin(d_r) * math.cos(brng))
    lon2 = lon1 + math.atan2(
        math.sin(brng) * math.sin(d_r) * math.cos(lat1),
        math.cos(d_r) - math.sin(lat1) * math.sin(lat2),
    )
    return math.degrees(lat2), math.degrees(lon2)


def _bearing(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlon = lon2 - lon1
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return math.degrees(math.atan2(x, y))


def build_corridor_grid(route: dict) -> list:
    """
    route: a dict from routing.get_routes() (uses "coordinates", a list of [lon, lat]).
    Returns a list of {"lat": float, "lon": float} grid points.
    """
    coords = route["coordinates"]
    n = len(coords)
    if n < 2:
        lon, lat = coords[0]
        return [{"lat": lat, "lon": lon}]

    grid = []
    seen = set()
    for i in range(ALONG_ROUTE_SAMPLES):
        idx = min(int(i / (ALONG_ROUTE_SAMPLES - 1) * (n - 1)), n - 2) if ALONG_ROUTE_SAMPLES > 1 else 0
        lon0, lat0 = coords[idx]
        lon1, lat1 = coords[min(idx + 1, n - 1)]
        bearing = _bearing(lat0, lon0, lat1, lon1)
        perpendicular = bearing + 90

        for offset in LATERAL_OFFSETS_MILES:
            if offset == 0:
                plat, plon = lat0, lon0
            else:
                plat, plon = _destination_point(lat0, lon0, perpendicular, offset)
            key = (round(plat, 3), round(plon, 3))
            if key in seen:
                continue
            seen.add(key)
            grid.append({"lat": round(plat, 5), "lon": round(plon, 5)})

    return grid


def build_heatmap_series(grid: list, weather_lookup: dict) -> list:
    """
    Attach each grid point's hourly wind/rain/snow arrays (hours 0..48 from
    the forecast's own start, which is "now" -- see note in weather.py) for
    the frontend slider to index into directly.
    """
    out = []
    for point in grid:
        key = (round(point["lat"], 4), round(point["lon"], 4))
        hourly = weather_lookup.get(key)
        if hourly is None or not hourly["time"]:
            out.append({**point, "hours": []})
            continue

        hours = []
        for h in range(min(HEATMAP_HOURS, len(hourly["time"]))):
            wind = hourly["wind_mph"][h] or 0.0
            rain = hourly["rain_in"][h] or 0.0
            snow = hourly["snow_in"][h] or 0.0
            level = classify_weather_only(wind, rain, snow)
            hours.append(
                {
                    "hour_offset": h,
                    "time": hourly["time"][h],
                    "wind_mph": round(wind, 1),
                    "rain_in_hr": round(rain, 2),
                    "snow_in_hr": round(snow, 2),
                    "risk_rank": int(level),
                    "risk_label": level.label,
                }
            )
        out.append({**point, "hours": hours})
    return out
