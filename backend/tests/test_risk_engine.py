from django.test import SimpleTestCase

from services.risk_engine import (
    classify_rain_risk,
    classify_snow_risk,
    classify_wind_risk,
    evaluate_checkpoint_risk,
)


class RiskEngineThresholdTests(SimpleTestCase):
    def test_wind_thresholds_exact_boundaries(self):
        self.assertEqual(classify_wind_risk(0.0), "LOW")
        self.assertEqual(classify_wind_risk(24.9), "LOW")
        self.assertEqual(classify_wind_risk(25.0), "MODERATE")
        self.assertEqual(classify_wind_risk(34.0), "MODERATE")
        self.assertEqual(classify_wind_risk(34.9), "MODERATE")
        self.assertEqual(classify_wind_risk(35.0), "HIGH")
        self.assertEqual(classify_wind_risk(44.0), "HIGH")
        self.assertEqual(classify_wind_risk(44.9), "HIGH")
        self.assertEqual(classify_wind_risk(45.0), "SEVERE")
        self.assertEqual(classify_wind_risk(54.0), "SEVERE")
        self.assertEqual(classify_wind_risk(54.9), "SEVERE")
        self.assertEqual(classify_wind_risk(55.0), "NO_TRAVEL")
        self.assertEqual(classify_wind_risk(72.0), "NO_TRAVEL")

    def test_rain_thresholds_exact_boundaries(self):
        self.assertEqual(classify_rain_risk(0.0), "LOW")
        self.assertEqual(classify_rain_risk(0.09), "LOW")
        self.assertEqual(classify_rain_risk(0.10), "MODERATE")
        self.assertEqual(classify_rain_risk(0.24), "MODERATE")
        self.assertEqual(classify_rain_risk(0.25), "HIGH")
        self.assertEqual(classify_rain_risk(0.49), "HIGH")
        self.assertEqual(classify_rain_risk(0.50), "SEVERE")
        self.assertEqual(classify_rain_risk(1.00), "SEVERE")
        self.assertEqual(classify_rain_risk(1.01), "NO_TRAVEL")

    def test_snow_thresholds_exact_boundaries(self):
        self.assertEqual(classify_snow_risk(0.0), "LOW")
        self.assertEqual(classify_snow_risk(0.49), "LOW")
        self.assertEqual(classify_snow_risk(0.50), "MODERATE")
        self.assertEqual(classify_snow_risk(0.99), "MODERATE")
        self.assertEqual(classify_snow_risk(1.00), "HIGH")
        self.assertEqual(classify_snow_risk(1.99), "HIGH")
        self.assertEqual(classify_snow_risk(2.00), "SEVERE")
        self.assertEqual(classify_snow_risk(3.00), "SEVERE")
        self.assertEqual(classify_snow_risk(3.01), "NO_TRAVEL")

    def test_multiple_conditions_highest_wins(self):
        result = evaluate_checkpoint_risk(
            wind_speed=20.0,       # LOW
            rain_intensity=0.35,   # HIGH
            snow_intensity=2.40,   # SEVERE
            load_weight=20000,
        )
        self.assertEqual(result.risk_level, "SEVERE")
        self.assertIn("snow", result.explanation.lower())

    def test_load_rule_1_wind_55_plus_any_load(self):
        light = evaluate_checkpoint_risk(55.0, 0.0, 0.0, load_weight=5000)
        heavy = evaluate_checkpoint_risk(60.0, 0.0, 0.0, load_weight=48000)
        self.assertEqual(light.risk_level, "NO_TRAVEL")
        self.assertEqual(heavy.risk_level, "NO_TRAVEL")
        self.assertEqual(light.load_rule_applied, "RULE_1_WIND_55_PLUS")

    def test_load_rule_2_wind_45_to_54_over_30000_lb(self):
        at_limit = evaluate_checkpoint_risk(48.0, 0.0, 0.0, load_weight=30000)
        over_limit = evaluate_checkpoint_risk(45.0, 0.0, 0.0, load_weight=30001)
        self.assertEqual(at_limit.risk_level, "SEVERE")
        self.assertEqual(over_limit.risk_level, "NO_TRAVEL")
        self.assertEqual(over_limit.load_rule_applied, "RULE_2_WIND_45_54_HEAVY_LOAD")
        self.assertIn("30,001 lb", over_limit.explanation)

    def test_load_rule_3_wind_35_to_44_over_40000_lb(self):
        at_limit = evaluate_checkpoint_risk(40.0, 0.0, 0.0, load_weight=40000)
        over_limit = evaluate_checkpoint_risk(40.0, 0.0, 0.0, load_weight=42000)
        self.assertEqual(at_limit.risk_level, "HIGH")
        self.assertEqual(over_limit.risk_level, "SEVERE")
        self.assertEqual(over_limit.load_rule_applied, "RULE_3_WIND_35_44_HEAVY_LOAD")
        self.assertIn("40.0 mph", over_limit.explanation)
        self.assertIn("42,000 lb", over_limit.explanation)

    def test_load_rule_does_not_downgrade_higher_precip_risk(self):
        result = evaluate_checkpoint_risk(
            wind_speed=40.0,
            rain_intensity=1.20,  # NO_TRAVEL
            snow_intensity=0.0,
            load_weight=42000,
        )
        self.assertEqual(result.risk_level, "NO_TRAVEL")

    def test_forecast_unavailable_handled_explicitly(self):
        result = evaluate_checkpoint_risk(
            wind_speed=None,
            rain_intensity=None,
            snow_intensity=None,
            load_weight=35000,
            forecast_available=False,
            forecast_note="Beyond 7-day horizon.",
        )
        self.assertEqual(result.risk_level, "UNAVAILABLE")
        self.assertIn("Forecast unavailable", result.explanation)
