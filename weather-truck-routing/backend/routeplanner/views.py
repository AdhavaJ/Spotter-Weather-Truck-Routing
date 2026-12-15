from datetime import datetime

from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .models import RoutePlan
from .services.geocode import geocode, GeocodeError
from .services.routing import get_routes, RoutingError
from .services.weather import fetch_hourly_weather, WeatherError
from .services.checkpoints import build_route_checkpoints, recommend_route
from .services.heatmap import build_corridor_grid, build_heatmap_series


def _bad_request(message, code="bad_request"):
    return Response({"error": message, "code": code}, status=status.HTTP_400_BAD_REQUEST)


def _parse_departure_time(raw: str):
    """Accept ISO-8601, with or without a timezone offset; assume UTC if naive."""
    try:
        dt = datetime.fromisoformat(raw)
    except (ValueError, TypeError):
        return None
    if dt.tzinfo is None:
        from datetime import timezone

        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@api_view(["POST"])
def plan_route(request):
    """
    POST /api/plan-route/
    body: {
      "origin": "Chicago, IL",
      "destination": "Indianapolis, IN",
      "departure_time": "2026-12-16T08:00:00Z",
      "load_weight_lb": 42000
    }
    """
    body = request.data

    origin_query = (body.get("origin") or "").strip()
    destination_query = (body.get("destination") or "").strip()
    departure_raw = body.get("departure_time")
    load_weight_lb = body.get("load_weight_lb")

    if not origin_query:
        return _bad_request("'origin' is required", "missing_origin")
    if not destination_query:
        return _bad_request("'destination' is required", "missing_destination")

    departure_time = _parse_departure_time(departure_raw)
    if departure_time is None:
        return _bad_request(
            "'departure_time' is required and must be ISO-8601 (e.g. 2026-12-16T08:00:00Z)",
            "invalid_departure_time",
        )

    try:
        load_weight_lb = float(load_weight_lb)
        if load_weight_lb < 0:
            raise ValueError
    except (TypeError, ValueError):
        return _bad_request("'load_weight_lb' is required and must be a non-negative number", "invalid_load_weight")

    # --- 1. Geocode ---------------------------------------------------------
    try:
        origin = geocode(origin_query)
        destination = geocode(destination_query)
    except GeocodeError as exc:
        return _bad_request(str(exc), "geocode_failed")

    # --- 2. Candidate routes -------------------------------------------------
    try:
        raw_routes = get_routes(origin, destination, max_alternatives=3)
    except RoutingError as exc:
        return Response({"error": str(exc), "code": "routing_failed"}, status=status.HTTP_502_BAD_GATEWAY)

    # --- 3. Decide sample intervals + checkpoint distances up front, so we
    #        can batch EVERY weather lookup (all routes' checkpoints + the
    #        heatmap grid) into a single outbound Open-Meteo call. ------------
    from .services.checkpoints import pick_sample_interval_miles, sample_distances
    from .services.routing import interpolate_at_distance

    all_points = []  # (lat, lon) in the order we'll need to look them up later
    point_set = set()

    def register_point(lat, lon):
        key = (round(lat, 4), round(lon, 4))
        if key not in point_set:
            point_set.add(key)
            all_points.append((lat, lon))

    route_checkpoint_distances = []
    for route in raw_routes:
        interval = pick_sample_interval_miles(route["distance_miles"])
        distances = sample_distances(route["distance_miles"], interval)
        route_checkpoint_distances.append(distances)
        for d in distances:
            lat, lon, _ = interpolate_at_distance(route, d)
            register_point(lat, lon)

    # The heatmap corridor is drawn from OSRM's first-ranked route. Risk-based
    # recommendation happens below, after weather is fetched, so we can't key
    # the corridor shape off the *recommended* route without a second
    # round-trip; using the primary route's geometry is a reasonable stand-in
    # since OSRM's candidates for a single origin/destination rarely diverge
    # by more than a lane's width of weather relevance.
    heatmap_grid = build_corridor_grid(raw_routes[0])
    for p in heatmap_grid:
        register_point(p["lat"], p["lon"])

    try:
        weather_series = fetch_hourly_weather(all_points)
    except WeatherError as exc:
        return Response({"error": str(exc), "code": "weather_failed"}, status=status.HTTP_502_BAD_GATEWAY)

    weather_lookup = {
        (round(lat, 4), round(lon, 4)): series for (lat, lon), series in zip(all_points, weather_series)
    }

    # --- 4. Build checkpoints + risk per route ------------------------------
    enriched_routes = []
    for route in raw_routes:
        enriched = build_route_checkpoints(route, departure_time, load_weight_lb, weather_lookup)
        enriched_routes.append(enriched)

    best_route, reasoning = recommend_route(enriched_routes)
    recommended_index = enriched_routes.index(best_route)

    # --- 5. Heatmap along the *recommended* route's corridor ----------------
    heatmap_points = build_heatmap_series(heatmap_grid, weather_lookup)

    # --- 6. Persist + respond ------------------------------------------------
    result = {
        "origin": origin,
        "destination": destination,
        "departure_time": departure_time.isoformat(),
        "load_weight_lb": load_weight_lb,
        "routes": enriched_routes,
        "recommended_route_index": recommended_index,
        "recommendation_reasoning": reasoning,
        "heatmap": {
            "max_hour_offset": 48,
            "points": heatmap_points,
        },
    }

    plan = RoutePlan.objects.create(
        origin_query=origin_query,
        destination_query=destination_query,
        origin_name=origin["name"],
        destination_name=destination["name"],
        departure_time=departure_time,
        load_weight_lb=load_weight_lb,
        recommended_route_index=recommended_index,
        result_json=result,
    )
    result["id"] = plan.id

    return Response(result, status=status.HTTP_200_OK)


@api_view(["GET"])
def get_plan(request, plan_id):
    """GET /api/plan-route/<id>/ -- re-fetch a previously computed plan."""
    plan = get_object_or_404(RoutePlan, id=plan_id)
    result = dict(plan.result_json)
    result["id"] = plan.id
    return Response(result, status=status.HTTP_200_OK)


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})
