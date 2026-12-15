"""
Weather forecasts via Open-Meteo (free, no API key required).

Open-Meteo lets one HTTP request carry a comma-separated list of
latitude/longitude pairs and returns one hourly forecast series per
point, covering the requested number of forecast days. We exploit
this to fetch weather for every checkpoint of every candidate route
AND every heatmap grid cell in a single outbound call, instead of one
call per point.

Each point's "hourly" block already spans the full forecast window
(we request forecast_days=16, Open-Meteo's max, which comfortably
covers the 0-48h heatmap slider plus any checkpoint ETA on a long
multi-day haul), so looking up "weather at point P, H hours from now"
is just an array index -- no extra requests needed for the heatmap's
time slider.
"""
from datetime import datetime, timezone

import requests
from django.conf import settings

FORECAST_DAYS = 16  # Open-Meteo's maximum; gives headroom past the 48h heatmap window.


class WeatherError(Exception):
    pass


def fetch_hourly_weather(points: list) -> list:
    """
    points: list of (lat, lon) tuples.
    Returns a list (same order/length as `points`) of dicts:
      {"time": [iso strings...], "wind_mph": [...], "rain_in": [...], "snow_in": [...]}
    """
    if not points:
        return []

    lats = ",".join(f"{lat:.5f}" for lat, _ in points)
    lons = ",".join(f"{lon:.5f}" for _, lon in points)

    params = {
        "latitude": lats,
        "longitude": lons,
        "hourly": "wind_speed_10m,rain,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "forecast_days": FORECAST_DAYS,
        "timezone": "UTC",
    }

    try:
        resp = requests.get(settings.OPEN_METEO_BASE_URL, params=params, timeout=25)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise WeatherError(f"Weather service unavailable: {exc}") from exc

    data = resp.json()

    # Open-Meteo returns a single object (not a list) when only one point was requested.
    if isinstance(data, dict):
        data = [data]

    if len(data) != len(points):
        raise WeatherError("Weather service returned an unexpected number of locations")

    results = []
    for entry in data:
        if "error" in entry or "hourly" not in entry:
            results.append({"time": [], "wind_mph": [], "rain_in": [], "snow_in": []})
            continue
        hourly = entry["hourly"]
        results.append(
            {
                "time": hourly.get("time", []),
                "wind_mph": hourly.get("wind_speed_10m", []),
                "rain_in": hourly.get("rain", []),
                "snow_in": hourly.get("snowfall", []),
            }
        )
    return results


def nearest_hour_index(hourly_times: list, target_dt: datetime) -> int:
    """
    hourly_times: list of ISO-8601 strings (UTC, no offset -- Open-Meteo's
    "timezone": "UTC" setting means these are plain naive-looking UTC stamps).
    Returns the index of the closest hour, or -1 if the target is outside
    the returned forecast window (e.g. a departure many days in the future
    beyond the 16-day forecast horizon, or in the past).
    """
    if not hourly_times:
        return -1

    target = target_dt.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0, tzinfo=None)

    try:
        start = datetime.fromisoformat(hourly_times[0])
    except ValueError:
        return -1

    delta_hours = round((target - start).total_seconds() / 3600)
    if 0 <= delta_hours < len(hourly_times):
        return delta_hours
    return -1
