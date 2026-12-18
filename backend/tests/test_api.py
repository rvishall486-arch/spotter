from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from routes.models import RouteOption, RouteSearch


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class RouteAPITests(APITestCase):
    def test_health_endpoint(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["status"], "ok")
        self.assertEqual(resp.json()["database"], "connected")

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

    def test_analyze_end_to_end_demo_mode_persists_and_returns_three_routes(self):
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
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()

        self.assertTrue(data["is_demo"])
        self.assertEqual(len(data["route_options"]), 3)
        self.assertEqual(RouteSearch.objects.count(), 1)
        self.assertEqual(RouteOption.objects.count(), 3)

        # Verify history, detail, and stats endpoints
        hist = self.client.get("/api/routes/history/")
        self.assertEqual(hist.status_code, status.HTTP_200_OK)
        self.assertEqual(hist.json()["count"], 1)

        detail = self.client.get(f"/api/routes/{data['id']}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(len(detail.json()["route_options"]), 3)

        stats = self.client.get("/api/routes/stats/")
        self.assertEqual(stats.status_code, status.HTTP_200_OK)
        self.assertEqual(stats.json()["total_routes_analyzed"], 1)

        # Verify 0-48h weather corridor slider endpoint
        first_option_id = data["route_options"][0]["id"]
        wx_resp = self.client.post(
            "/api/routes/weather/",
            {"route_option_id": first_option_id},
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
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()
        self.assertFalse(data["is_demo"])

        options = {o["route_index"]: o for o in data["route_options"]}
        self.assertEqual(options[1]["overall_risk"], "SEVERE")
        self.assertFalse(options[1]["is_recommended"])
        self.assertTrue(options[2]["is_recommended"])  # Route 2 wins despite longer duration
        self.assertGreater(options[3]["unavailable_checkpoints"], 0)
