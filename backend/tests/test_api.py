from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework import status
from rest_framework.test import APIClient


class RouteAPITests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def test_health_endpoint(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["status"], "ok")
        self.assertNotIn("database", resp.json())

    def test_analyze_validation_rejects_invalid_inputs(self):
        bad_payload = {
            "origin": "Chicago, IL",
            "destination": "Chicago, IL",
            "departure_datetime": datetime.now(timezone.utc).isoformat(),
            "load_weight": 50,  # below min 1000
            "checkpoint_interval": 17,  # invalid interval
        }
        resp = self.client.post("/api/routes/analyze/", bad_payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_analyze_end_to_end_demo_mode_returns_three_routes_without_persistence(self):
        dep = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
        payload = {
            "origin": "Chicago, IL",
            "destination": "Denver, CO",
            "departure_datetime": dep.isoformat(),
            "load_weight": 42000,
            "checkpoint_interval": 50,
            "demo_mode": True,
        }
        resp = self.client.post("/api/routes/analyze/", payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()

        self.assertTrue(data["is_demo"])
        self.assertEqual(len(data["route_options"]), 3)
        self.assertNotIn("id", data)
        self.assertTrue(data["route_options"][0]["checkpoints"])

        # The heatmap uses request-scoped geometry instead of a stored route ID.
        first_option = data["route_options"][0]
        wx_resp = self.client.post(
            "/api/routes/weather/",
            {
                "route_geometry": first_option["geometry"],
                "route_distance": first_option["distance"],
                "departure_datetime": data["departure_datetime"],
                "load_weight": data["load_weight"],
                "route_index": first_option["route_index"],
                "demo_mode": True,
            },
            format="json",
        )
        self.assertEqual(wx_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(wx_resp.json()["frames"]), 49)  # 0..48h inclusive

    @patch("routes.views.fetch_forecasts_for_checkpoints")
    @patch("routes.views.generate_three_routes")
    @patch("routes.views.geocode_location")
    def test_analyze_with_mocked_live_providers_and_unavailable_forecast(
        self,
        mock_geocode,
        mock_routes,
        mock_weather,
    ):
        mock_geocode.side_effect = [
            {"name": "Chicago, IL", "display_name": "Chicago, IL", "lat": 41.88, "lng": -87.63, "is_demo": False, "provider": "nominatim"},
            {"name": "Kansas City, MO", "display_name": "Kansas City, MO", "lat": 39.10, "lng": -94.58, "is_demo": False, "provider": "nominatim"},
        ]
        mock_routes.return_value = {
            "provider": "osrm",
            "is_demo": False,
            "routes": [
                {"route_index": 1, "route_name": "Route 1", "distance": 100.0, "duration": 100.0, "geometry": [[41.88, -87.63], [39.10, -94.58]]},
                {"route_index": 2, "route_name": "Route 2", "distance": 110.0, "duration": 115.0, "geometry": [[41.88, -87.63], [40.0, -91.0], [39.10, -94.58]]},
                {"route_index": 3, "route_name": "Route 3", "distance": 120.0, "duration": 125.0, "geometry": [[41.88, -87.63], [40.5, -90.0], [39.10, -94.58]]},
            ],
        }

        def fake_weather(cp_inputs, base_time, route_index, use_demo):
            forecasts = []
            for idx, _ in enumerate(cp_inputs):
                if route_index == 1:
                    forecasts.append({
                        "forecast_available": True,
                        "forecast_source": "open_meteo",
                        "is_demo": False,
                        "forecast_note": "Matched",
                        "wind_speed": 41.0,  # with 42k lb -> SEVERE
                        "rain_intensity": 0.0,
                        "snow_intensity": 0.0,
                        "temperature_f": 45.0,
                        "weather_condition": "Windy",
                    })
                elif route_index == 2:
                    forecasts.append({
                        "forecast_available": True,
                        "forecast_source": "open_meteo",
                        "is_demo": False,
                        "forecast_note": "Matched",
                        "wind_speed": 12.0,
                        "rain_intensity": 0.02,
                        "snow_intensity": 0.0,
                        "temperature_f": 52.0,
                        "weather_condition": "Clear Sky",
                    })
                else:
                    forecasts.append({
                        "forecast_available": idx == 0,
                        "forecast_source": "open_meteo",
                        "is_demo": False,
                        "forecast_note": "Outside horizon" if idx > 0 else "Matched",
                        "wind_speed": 15.0 if idx == 0 else None,
                        "rain_intensity": 0.0 if idx == 0 else None,
                        "snow_intensity": 0.0 if idx == 0 else None,
                        "temperature_f": 50.0 if idx == 0 else None,
                        "weather_condition": "Clear" if idx == 0 else "Forecast Unavailable",
                    })
            return forecasts, "open_meteo", False

        mock_weather.side_effect = fake_weather

        dep = datetime.now(timezone.utc) + timedelta(hours=3)
        resp = self.client.post(
            "/api/routes/analyze/",
            {
                "origin": "Chicago, IL",
                "destination": "Kansas City, MO",
                "departure_datetime": dep.isoformat(),
                "load_weight": 42000,
                "checkpoint_interval": 50,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertFalse(data["is_demo"])

        options = {o["route_index"]: o for o in data["route_options"]}
        self.assertEqual(options[1]["overall_risk"], "SEVERE")
        self.assertFalse(options[1]["is_recommended"])
        self.assertTrue(options[2]["is_recommended"])  # Route 2 wins despite longer duration
        self.assertGreater(options[3]["unavailable_checkpoints"], 0)
