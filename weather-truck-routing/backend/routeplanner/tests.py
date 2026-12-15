import json
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from django.test import SimpleTestCase, TestCase
from .services.risk import classify_weather

class RiskThresholdTests(SimpleTestCase):
    def test_wind_boundaries(self):
        for speed, expected in [(24.9,"low"),(25,"moderate"),(34.9,"moderate"),(35,"high"),(44.9,"high"),(45,"severe"),(54.9,"severe"),(55,"no_travel")]:
            self.assertEqual(classify_weather(speed,0,0)["risk_level"], expected)
    def test_precipitation_boundaries(self):
        for rain, expected in [(.099,"low"),(.10,"moderate"),(.25,"moderate"),(.251,"high"),(.50,"high"),(.501,"severe"),(1,"severe"),(1.001,"no_travel")]:
            self.assertEqual(classify_weather(0,rain,0)["risk_level"], expected)
        for snow, expected in [(.49,"low"),(.5,"moderate"),(1,"moderate"),(1.01,"high"),(2,"high"),(2.01,"severe"),(3,"severe"),(3.01,"no_travel")]:
            self.assertEqual(classify_weather(0,0,snow)["risk_level"], expected)
    def test_load_escalations(self):
        self.assertEqual(classify_weather(45,0,0,30000)["risk_level"],"severe")
        self.assertEqual(classify_weather(45,0,0,30001)["risk_level"],"no_travel")
        self.assertEqual(classify_weather(35,0,0,40001)["risk_level"],"severe")
        self.assertEqual(classify_weather(55,0,0,1)["risk_level"],"no_travel")

class RoutePlanPipelineTests(TestCase):
    def test_route_plan_contains_eta_checkpoints_and_forecast(self):
        departure = datetime.now(timezone.utc) + timedelta(hours=3)
        route = {"distance": 160934.4, "duration": 3600,
                 "geometry": {"coordinates": [[-87.63,41.88],[-87.0,41.3],[-86.16,39.77]]}}
        def fake_weather(points, _departure, hourly=False):
            times = [(departure.replace(minute=0,second=0,microsecond=0)+timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(73)]
            return [{"times":times,"wind":[10]*73,"rain":[0]*73,"snow":[0]*73} for _ in points]
        with patch("routeplanner.views.geocode", side_effect=[{"lat":41.88,"lon":-87.63,"name":"Chicago"},{"lat":39.77,"lon":-86.16,"name":"Indianapolis"}]), \
             patch("routeplanner.views.get_routes", return_value=[route]), patch("routeplanner.views.weather_for", side_effect=fake_weather):
            response = self.client.post("/api/plan-route/", data=json.dumps({"origin":"Chicago","destination":"Indianapolis","departure_time":departure.isoformat(),"load_weight_lb":32000,"checkpoint_spacing_miles":25}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["recommended_route_index"], 0)
        self.assertGreaterEqual(len(payload["routes"][0]["checkpoints"]), 2)
        self.assertIn("eta", payload["routes"][0]["checkpoints"][1])
        self.assertEqual(len(payload["heatmap"]["points"][0]["hours"]), 49)
