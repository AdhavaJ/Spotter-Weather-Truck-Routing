from django.test import TestCase

from .services.risk import RiskLevel, assess_checkpoint_risk, classify_weather_only
from .services.checkpoints import pick_sample_interval_miles, sample_distances
from .services.heatmap import build_corridor_grid


class WeatherOnlyClassificationTests(TestCase):
    def test_low_wind_rain_snow(self):
        self.assertEqual(classify_weather_only(10, 0.02, 0.1), RiskLevel.LOW)

    def test_wind_boundaries(self):
        self.assertEqual(classify_weather_only(24.9, 0, 0), RiskLevel.LOW)
        self.assertEqual(classify_weather_only(25, 0, 0), RiskLevel.MODERATE)
        self.assertEqual(classify_weather_only(34.9, 0, 0), RiskLevel.MODERATE)
        self.assertEqual(classify_weather_only(35, 0, 0), RiskLevel.HIGH)
        self.assertEqual(classify_weather_only(44.9, 0, 0), RiskLevel.HIGH)
        self.assertEqual(classify_weather_only(45, 0, 0), RiskLevel.SEVERE)
        self.assertEqual(classify_weather_only(54.9, 0, 0), RiskLevel.SEVERE)
        self.assertEqual(classify_weather_only(55, 0, 0), RiskLevel.NO_TRAVEL)

    def test_rain_boundaries(self):
        self.assertEqual(classify_weather_only(0, 0.09, 0), RiskLevel.LOW)
        self.assertEqual(classify_weather_only(0, 0.10, 0), RiskLevel.MODERATE)
        self.assertEqual(classify_weather_only(0, 0.24, 0), RiskLevel.MODERATE)
        self.assertEqual(classify_weather_only(0, 0.25, 0), RiskLevel.HIGH)
        self.assertEqual(classify_weather_only(0, 0.49, 0), RiskLevel.HIGH)
        self.assertEqual(classify_weather_only(0, 0.50, 0), RiskLevel.SEVERE)
        self.assertEqual(classify_weather_only(0, 1.00, 0), RiskLevel.SEVERE)  # inclusive per brief's ">1.00"
        self.assertEqual(classify_weather_only(0, 1.01, 0), RiskLevel.NO_TRAVEL)

    def test_snow_boundaries(self):
        self.assertEqual(classify_weather_only(0, 0, 0.49), RiskLevel.LOW)
        self.assertEqual(classify_weather_only(0, 0, 0.5), RiskLevel.MODERATE)
        self.assertEqual(classify_weather_only(0, 0, 0.99), RiskLevel.MODERATE)
        self.assertEqual(classify_weather_only(0, 0, 1.0), RiskLevel.HIGH)
        self.assertEqual(classify_weather_only(0, 0, 1.99), RiskLevel.HIGH)
        self.assertEqual(classify_weather_only(0, 0, 2.0), RiskLevel.SEVERE)
        self.assertEqual(classify_weather_only(0, 0, 3.0), RiskLevel.SEVERE)  # inclusive per brief's ">3.0"
        self.assertEqual(classify_weather_only(0, 0, 3.01), RiskLevel.NO_TRAVEL)

    def test_worst_condition_wins(self):
        # moderate wind + severe rain -> severe
        self.assertEqual(classify_weather_only(26, 0.6, 0), RiskLevel.SEVERE)


class LoadEscalationTests(TestCase):
    def test_extreme_wind_always_no_travel(self):
        result = assess_checkpoint_risk(wind_mph=60, rain_in_hr=0, snow_in_hr=0, load_weight_lb=1000)
        self.assertEqual(result.level, RiskLevel.NO_TRAVEL)

    def test_heavy_load_escalates_severe_to_no_travel(self):
        # 50 mph wind alone -> Severe; with >30,000 lb load -> No Travel
        light = assess_checkpoint_risk(wind_mph=50, rain_in_hr=0, snow_in_hr=0, load_weight_lb=20000)
        heavy = assess_checkpoint_risk(wind_mph=50, rain_in_hr=0, snow_in_hr=0, load_weight_lb=35000)
        self.assertEqual(light.level, RiskLevel.SEVERE)
        self.assertEqual(heavy.level, RiskLevel.NO_TRAVEL)

    def test_heavy_load_escalates_high_to_severe(self):
        # 40 mph wind alone -> High; with >40,000 lb load -> Severe
        light = assess_checkpoint_risk(wind_mph=40, rain_in_hr=0, snow_in_hr=0, load_weight_lb=20000)
        heavy = assess_checkpoint_risk(wind_mph=40, rain_in_hr=0, snow_in_hr=0, load_weight_lb=45000)
        self.assertEqual(light.level, RiskLevel.HIGH)
        self.assertEqual(heavy.level, RiskLevel.SEVERE)

    def test_load_rule_boundary_exact_30000_not_escalated(self):
        # Rule says ">30,000 lb", so exactly 30,000 lb should NOT escalate.
        result = assess_checkpoint_risk(wind_mph=50, rain_in_hr=0, snow_in_hr=0, load_weight_lb=30000)
        self.assertEqual(result.level, RiskLevel.SEVERE)

    def test_load_rule_boundary_exact_40000_not_escalated(self):
        result = assess_checkpoint_risk(wind_mph=40, rain_in_hr=0, snow_in_hr=0, load_weight_lb=40000)
        self.assertEqual(result.level, RiskLevel.HIGH)

    def test_escalation_never_downgrades(self):
        # Severe rain + light wind/load should stay Severe, not get
        # downgraded by a load rule that only applies to a different wind band.
        result = assess_checkpoint_risk(wind_mph=10, rain_in_hr=0.6, snow_in_hr=0, load_weight_lb=45000)
        self.assertEqual(result.level, RiskLevel.SEVERE)


class SamplingIntervalTests(TestCase):
    def test_short_route_10mi(self):
        self.assertEqual(pick_sample_interval_miles(50), 10)
        self.assertEqual(pick_sample_interval_miles(99.9), 10)

    def test_medium_route_25mi(self):
        self.assertEqual(pick_sample_interval_miles(100), 25)
        self.assertEqual(pick_sample_interval_miles(300), 25)

    def test_long_route_50mi(self):
        self.assertEqual(pick_sample_interval_miles(300.1), 50)
        self.assertEqual(pick_sample_interval_miles(1500), 50)

    def test_sample_distances_includes_start_and_end(self):
        distances = sample_distances(105, 25)
        self.assertEqual(distances[0], 0.0)
        self.assertEqual(distances[-1], 105)
        self.assertIn(25.0, distances)
        self.assertIn(100.0, distances)


class CorridorGridTests(TestCase):
    def test_grid_has_points_for_simple_route(self):
        route = {
            "coordinates": [[-86.15, 39.76], [-86.0, 40.0], [-85.9, 40.2]],
        }
        grid = build_corridor_grid(route)
        self.assertGreater(len(grid), 0)
        for p in grid:
            self.assertIn("lat", p)
            self.assertIn("lon", p)
