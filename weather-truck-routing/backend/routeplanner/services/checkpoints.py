"""
Builds weather/risk checkpoints along a route, and aggregates them into
per-route risk statistics used for the recommendation ranking.

Sampling interval rule
-----------------------
The brief asks to "sample weather every 10 / 25 / 50 miles" without
pinning down which interval applies when. We use route length as the
deciding factor -- short local routes get fine-grained 10-mile samples,
long interstate hauls fall back to coarser 50-mile samples so the
checkpoint count (and outbound weather-API payload) stays reasonable:

    < 100 miles  -> every 10 miles
    100-300 miles -> every 25 miles
    > 300 miles  -> every 50 miles

This is documented here and in the README since the brief leaves the
exact thresholds to the implementer's judgment.
"""
from datetime import timedelta

from .risk import RiskLevel, assess_checkpoint_risk
from .routing import interpolate_at_distance
from .weather import nearest_hour_index


def pick_sample_interval_miles(total_distance_miles: float) -> int:
    if total_distance_miles < 100:
        return 10
    if total_distance_miles <= 300:
        return 25
    return 50


def sample_distances(total_distance_miles: float, interval_miles: int) -> list:
    """Distances (miles) at which to drop a checkpoint: 0, interval, 2*interval, ..., total."""
    distances = [0.0]
    d = interval_miles
    while d < total_distance_miles:
        distances.append(float(d))
        d += interval_miles
    if distances[-1] != total_distance_miles:
        distances.append(total_distance_miles)
    return distances


def build_route_checkpoints(route: dict, departure_time, load_weight_lb: float, weather_lookup: dict) -> dict:
    """
    route: a dict from routing.get_routes()
    departure_time: timezone-aware datetime
    weather_lookup: maps (round(lat,4), round(lon,4)) -> hourly weather dict
                    (as produced by weather.fetch_hourly_weather, pre-fetched
                    for every checkpoint of every route in one batched call)

    Returns the route dict enriched with "checkpoints" and aggregate stats.
    """
    interval_miles = pick_sample_interval_miles(route["distance_miles"])
    distances = sample_distances(route["distance_miles"], interval_miles)

    checkpoints = []
    level_counts = {level: 0 for level in RiskLevel}

    for idx, dist in enumerate(distances):
        lat, lon, elapsed_s = interpolate_at_distance(route, dist)
        eta = departure_time + timedelta(seconds=elapsed_s)

        key = (round(lat, 4), round(lon, 4))
        hourly = weather_lookup.get(key)

        if hourly is None:
            wind_mph = rain_in = snow_in = 0.0
            forecast_available = False
        else:
            hour_idx = nearest_hour_index(hourly["time"], eta)
            if hour_idx == -1:
                wind_mph = rain_in = snow_in = 0.0
                forecast_available = False
            else:
                wind_mph = hourly["wind_mph"][hour_idx] or 0.0
                rain_in = hourly["rain_in"][hour_idx] or 0.0
                snow_in = hourly["snow_in"][hour_idx] or 0.0
                forecast_available = True

        if forecast_available:
            assessment = assess_checkpoint_risk(wind_mph, rain_in, snow_in, load_weight_lb)
        else:
            from .risk import RiskAssessment

            assessment = RiskAssessment(
                level=RiskLevel.LOW,
                wind_level=RiskLevel.LOW,
                rain_level=RiskLevel.LOW,
                snow_level=RiskLevel.LOW,
                reasons=["Forecast unavailable this far out -- treated as unknown/low for ranking purposes"],
            )

        level_counts[assessment.level] += 1

        checkpoint = {
            "seq": idx,
            "distance_miles": round(dist, 1),
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "eta": eta.isoformat(),
            "wind_mph": round(wind_mph, 1),
            "rain_in_hr": round(rain_in, 2),
            "snow_in_hr": round(snow_in, 2),
            "forecast_available": forecast_available,
            **assessment.to_dict(),
        }
        checkpoints.append(checkpoint)

    # Mileage-band aggregates: each checkpoint is treated as representative of
    # the interval leading up to it (an approximation -- see README).
    no_travel_miles = level_counts[RiskLevel.NO_TRAVEL] * interval_miles
    severe_miles = level_counts[RiskLevel.SEVERE] * interval_miles
    high_miles = level_counts[RiskLevel.HIGH] * interval_miles
    moderate_miles = level_counts[RiskLevel.MODERATE] * interval_miles

    avg_risk_score = sum(cp["risk_rank"] for cp in checkpoints) / len(checkpoints)
    max_level = max(RiskLevel(cp["risk_rank"]) for cp in checkpoints)

    route_out = {
        "geometry": route["geometry"],
        "distance_miles": round(route["distance_miles"], 1),
        "duration_minutes": round(route["duration_minutes"], 1),
        "summary": route["summary"],
        "sample_interval_miles": interval_miles,
        "checkpoints": checkpoints,
        "no_travel_miles": no_travel_miles,
        "severe_miles": severe_miles,
        "high_miles": high_miles,
        "moderate_miles": moderate_miles,
        "avg_risk_score": round(avg_risk_score, 3),
        "max_risk_level": max_level.label,
        "max_risk_rank": int(max_level),
    }
    return route_out


def recommend_route(routes: list) -> dict:
    """
    routes: list of route dicts from build_route_checkpoints().
    Ranking (best first): fewest No-Travel miles, fewest Severe miles,
    fewest High miles, lowest average risk, shortest travel time.
    (No-Travel miles is prepended to the brief's 4-step rule: a route with
    impassable conditions should never outrank one without, regardless of
    the other criteria.)
    Returns the chosen route dict plus a short human-readable reasoning list.
    """
    ranked = sorted(
        routes,
        key=lambda r: (
            r["no_travel_miles"],
            r["severe_miles"],
            r["high_miles"],
            r["avg_risk_score"],
            r["duration_minutes"],
        ),
    )
    best = ranked[0]
    reasons = [
        f"No-Travel miles: {best['no_travel_miles']}",
        f"Severe-risk miles: {best['severe_miles']}",
        f"High-risk miles: {best['high_miles']}",
        f"Average risk score: {best['avg_risk_score']} (0=Low .. 4=No Travel)",
        f"Travel time: {best['duration_minutes']:.0f} min",
    ]
    return best, reasons
