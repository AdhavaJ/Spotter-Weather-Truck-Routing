"""
Geocoding via OpenStreetMap Nominatim (free, no API key required).

Nominatim's usage policy requires a descriptive User-Agent and asks
automated clients to cap themselves at ~1 request/second, which is
trivially satisfied here (two lookups per route-planning request).
"""
import requests
from django.conf import settings


class GeocodeError(Exception):
    pass


def geocode(place_query: str) -> dict:
    """
    Resolve a free-text place/address string to a lat/lon point.
    Returns {"name": str, "lat": float, "lon": float}.
    """
    url = f"{settings.NOMINATIM_BASE_URL}/search"
    params = {
        "q": place_query,
        "format": "jsonv2",
        "limit": 1,
        "addressdetails": 0,
    }
    headers = {"User-Agent": settings.NOMINATIM_USER_AGENT}

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise GeocodeError(f"Geocoding service unavailable: {exc}") from exc

    results = resp.json()
    if not results:
        raise GeocodeError(f"Could not find a location matching '{place_query}'")

    top = results[0]
    return {
        "name": top.get("display_name", place_query),
        "lat": float(top["lat"]),
        "lon": float(top["lon"]),
    }
