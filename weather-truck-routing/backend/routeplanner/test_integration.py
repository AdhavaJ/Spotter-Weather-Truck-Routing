"""
End-to-end test of the POST /api/plan-route/ view with the three external
services (Nominatim, OSRM, Open-Meteo) mocked out using response shapes
copied from their real, documented JSON formats. This exercises the full
pipeline -- geocode -> route -> batch-weather -> checkpoint risk ->
recommendation -> heatmap -> persistence -- without needing live network
access (useful in sandboxed CI environments, and keeps tests fast/deterministic).

Live-network end-to-end testing against the real APIs was additionally
performed from a normal developer machine; see README "Testing" section.
"""
import json
from unittest.mock import patch

from django.test import TestCase, Client

from .models import RoutePlan


def fake_nominatim_response(query):
    if "chicago" in query.lower():
        return [{"display_name": "Chicago, Cook County, Illinois, USA", "lat": "41.8781", "lon": "-87.6298"}]
    return [{"display_name": "Indianapolis, Marion County, Indiana, USA", "lat": "39.7684", "lon": "-86.1581"}]


def fake_osrm_response():
    # A simple 5-coordinate straight-ish path from Chicago to Indianapolis
    # with per-segment annotation distance/duration, matching OSRM's actual
    # per-leg "annotation" shape (segment values, not cumulative).
    coords = [
        [-87.6298, 41.8781],
        [-87.2, 41.3],
        [-86.8, 40.7],
        [-86.4, 40.1],
        [-86.1581, 39.7684],
    ]
    seg_distances = [60000, 65000, 68000, 55000]  # meters
    seg_durations = [2200, 2400, 2500, 2000]  # seconds

    def route(summary_suffix=""):
        return {
            "distance": sum(seg_distances),
            "duration": sum(seg_durations),
            "geometry": {"type": "LineString", "coordinates": coords},
            "legs": [
                {
                    "distance": sum(seg_distances),
                    "duration": sum(seg_durations),
                    "summary": f"I-65 N{summary_suffix}",
                    "steps": [{"name": f"I-65 N{summary_suffix}"}, {"name": "US-31"}],
                    "annotation": {"distance": seg_distances, "duration": seg_durations},
                }
            ],
        }

    return {
        "code": "Ok",
        "waypoints": [{}, {}],
        "routes": [route(), route(" Alt1"), route(" Alt2")],
    }


def fake_open_meteo_response(num_points):
    """Simulate forecast_days=16 hourly data; vary wind by index so routes differ."""
    hours = 16 * 24
    base_time = "2026-12-16T00:00"
    times = [f"2026-12-{16 + h // 24:02d}T{h % 24:02d}:00" for h in range(hours)]

    results = []
    for i in range(num_points):
        # Make one specific pattern: moderate wind everywhere, a severe gust band for odd indices.
        wind = [20.0 + (15.0 if (i % 5 == 0 and 8 <= h % 24 <= 10) else 0.0) for h in range(hours)]
        rain = [0.0 for _ in range(hours)]
        snow = [0.0 for _ in range(hours)]
        results.append(
            {
                "hourly": {
                    "time": times,
                    "wind_speed_10m": wind,
                    "rain": rain,
                    "snowfall": snow,
                }
            }
        )
    return results


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class PlanRouteIntegrationTests(TestCase):
    @patch("requests.get")
    def test_plan_route_end_to_end(self, mock_get):
        # All three services call the same global `requests.get`, so a single
        # patch dispatches by URL rather than by patch target.
        def dispatch(url, params=None, headers=None, timeout=None):
            if "nominatim" in url:
                return FakeResponse(fake_nominatim_response(params["q"]))
            if "router.project-osrm.org" in url or "/route/v1/" in url:
                return FakeResponse(fake_osrm_response())
            if "open-meteo" in url:
                num_points = len(params["latitude"].split(","))
                return FakeResponse(fake_open_meteo_response(num_points))
            raise AssertionError(f"Unexpected URL in test: {url}")

        mock_get.side_effect = dispatch

        client = Client()
        payload = {
            "origin": "Chicago, IL",
            "destination": "Indianapolis, IN",
            "departure_time": "2026-12-16T08:00:00Z",
            "load_weight_lb": 42000,
        }
        response = client.post("/api/plan-route/", data=json.dumps(payload), content_type="application/json")

        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()

        # Structural assertions
        self.assertIn("routes", data)
        self.assertEqual(len(data["routes"]), 3)
        self.assertIn("recommended_route_index", data)
        self.assertIn("recommendation_reasoning", data)
        self.assertIn("heatmap", data)
        self.assertGreater(len(data["heatmap"]["points"]), 0)

        for route in data["routes"]:
            self.assertIn("checkpoints", route)
            self.assertGreater(len(route["checkpoints"]), 1)
            first_cp = route["checkpoints"][0]
            self.assertEqual(first_cp["distance_miles"], 0.0)
            last_cp = route["checkpoints"][-1]
            self.assertAlmostEqual(last_cp["distance_miles"], route["distance_miles"], delta=0.2)
            for cp in route["checkpoints"]:
                self.assertIn("risk_level", cp)
                self.assertIn("eta", cp)
                self.assertTrue(cp["forecast_available"])

        # Persisted
        self.assertTrue(RoutePlan.objects.filter(id=data["id"]).exists())

        # Re-fetch endpoint
        refetch = client.get(f"/api/plan-route/{data['id']}/")
        self.assertEqual(refetch.status_code, 200)
        self.assertEqual(refetch.json()["origin"]["name"], data["origin"]["name"])

    def test_missing_fields_rejected(self):
        client = Client()
        response = client.post("/api/plan-route/", data=json.dumps({}), content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "missing_origin")
