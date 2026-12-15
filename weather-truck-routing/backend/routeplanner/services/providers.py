import math
import requests
from datetime import datetime, timedelta, timezone

TIMEOUT = 18
HEADERS = {"User-Agent": "WeatherAwareTruckRouting/1.0 (route safety demo)"}

def geocode(query):
    response = requests.get("https://nominatim.openstreetmap.org/search", params={"q": query, "format": "jsonv2", "limit": 1}, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    data = response.json()
    if not data: raise ValueError(f"Could not find location: {query}")
    return {"lat": float(data[0]["lat"]), "lon": float(data[0]["lon"]), "name": data[0]["display_name"]}

def get_routes(origin, destination):
    coords = f"{origin['lon']},{origin['lat']};{destination['lon']},{destination['lat']}"
    response = requests.get(f"https://router.project-osrm.org/route/v1/driving/{coords}", params={"overview":"full", "geometries":"geojson", "alternatives":3, "steps":"false"}, timeout=TIMEOUT)
    response.raise_for_status(); payload = response.json()
    if payload.get("code") != "Ok" or not payload.get("routes"): raise ValueError("Routing provider returned no routes")
    return payload["routes"][:3]

def haversine(a, b):
    lat1, lon1 = map(math.radians, a); lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2-lat1, lon2-lon1
    x = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return 3958.7613 * 2 * math.asin(math.sqrt(x))

def sample_line(coordinates, spacing_miles):
    """Return coordinate checkpoints at regular cumulative-mile intervals, including endpoints."""
    points = [(float(lat), float(lon)) for lon, lat in coordinates]
    if not points: return []
    segments = [haversine(points[i-1], points[i]) for i in range(1, len(points))]
    total = sum(segments)
    if total == 0: return [{"distance_miles": 0.0, "lat": points[0][0], "lon": points[0][1]}]
    targets = [0.0]; d = spacing_miles
    while d < total:
        targets.append(d); d += spacing_miles
    targets.append(total)
    result = []; segment_index = 0; cumulative = 0
    for target in targets:
        while segment_index < len(segments)-1 and cumulative + segments[segment_index] < target:
            cumulative += segments[segment_index]; segment_index += 1
        length = segments[segment_index] if segments else 0
        fraction = 0 if not length else (target-cumulative)/length
        a = points[segment_index]; b = points[min(segment_index+1, len(points)-1)]
        result.append({"distance_miles": round(target, 2), "lat": round(a[0]+(b[0]-a[0])*fraction, 5), "lon": round(a[1]+(b[1]-a[1])*fraction, 5)})
    return result

def weather_for(points, departure, hourly=False):
    """Batch location queries; Open-Meteo uses UTC timestamps and per-point hourly arrays."""
    if not points: return []
    out = []
    for start in range(0, len(points), 80):
        chunk = points[start:start+80]
        params = {"latitude": ",".join(str(p["lat"]) for p in chunk), "longitude": ",".join(str(p["lon"]) for p in chunk),
                  "hourly": "wind_speed_10m,precipitation,snowfall", "wind_speed_unit": "mph", "precipitation_unit": "inch", "timezone": "UTC", "forecast_days": 7}
        response = requests.get("https://api.open-meteo.com/v1/forecast", params=params, timeout=TIMEOUT); response.raise_for_status()
        payload = response.json(); entries = payload if isinstance(payload, list) else [payload]
        if len(entries) != len(chunk): raise ValueError("Weather provider returned an unexpected number of locations")
        for item in entries:
            times = item.get("hourly", {}).get("time", [])
            out.append({"times": times, "wind": item.get("hourly", {}).get("wind_speed_10m", []),
                        "rain": item.get("hourly", {}).get("precipitation", []), "snow": item.get("hourly", {}).get("snowfall", [])})
    return out

def select_weather(series, eta):
    if not series or not series.get("times"): return {"wind_mph": 0, "rain_in_hr": 0, "snow_in_hr": 0, "forecast_available": False}
    eta = eta.astimezone(timezone.utc)
    target = eta.replace(minute=0, second=0, microsecond=0)
    times = series["times"]
    try: idx = times.index(target.strftime("%Y-%m-%dT%H:%M"))
    except ValueError:
        try: idx = min(range(len(times)), key=lambda i: abs(datetime.fromisoformat(times[i]).replace(tzinfo=timezone.utc)-target))
        except (ValueError, TypeError): return {"wind_mph": 0, "rain_in_hr": 0, "snow_in_hr": 0, "forecast_available": False}
    return {"wind_mph": float(series["wind"][idx] or 0), "rain_in_hr": float(series["rain"][idx] or 0), "snow_in_hr": float(series["snow"][idx] or 0)/2.54, "forecast_available": True}
