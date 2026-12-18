from django.test import SimpleTestCase

from services.recommendation_service import NO_SAFE_ROUTE_WARNING, recommend_routes


class RecommendationServiceTests(SimpleTestCase):
    def _make_route(
        self,
        idx: int,
        severe: float = 0.0,
        high: float = 0.0,
        avg: float = 1.0,
        duration: float = 300.0,
        no_travel_cp: int = 0,
    ):
        return {
            "route_index": idx,
            "route_name": f"Route {idx}",
            "distance": 300.0,
            "duration": duration,
            "severe_risk_miles": severe,
            "high_risk_miles": high,
            "average_risk_score": avg,
            "no_travel_checkpoints": no_travel_cp,
            "no_travel_miles": 25.0 if no_travel_cp else 0.0,
            "unavailable_checkpoints": 0,
        }

    def test_priority_1_fewest_severe_miles_beats_faster_route(self):
        r1 = self._make_route(1, severe=20.0, high=0.0, avg=1.5, duration=200.0)
        r2 = self._make_route(2, severe=0.0, high=50.0, avg=2.4, duration=260.0)
        r3 = self._make_route(3, severe=10.0, high=10.0, avg=1.8, duration=210.0)

        res = recommend_routes([r1, r2, r3])
        self.assertFalse(res["no_safe_route"])
        self.assertEqual(res["recommended_route_index"], 2)
        self.assertTrue(r2["is_recommended"])

    def test_priority_2_fewest_high_miles_tiebreaker(self):
        r1 = self._make_route(1, severe=0.0, high=30.0, avg=1.3, duration=200.0)
        r2 = self._make_route(2, severe=0.0, high=10.0, avg=1.9, duration=250.0)
        r3 = self._make_route(3, severe=0.0, high=40.0, avg=1.4, duration=210.0)

        res = recommend_routes([r1, r2, r3])
        self.assertEqual(res["recommended_route_index"], 2)

    def test_priority_3_lowest_avg_risk_tiebreaker(self):
        r1 = self._make_route(1, severe=0.0, high=10.0, avg=1.8, duration=190.0)
        r2 = self._make_route(2, severe=0.0, high=10.0, avg=1.2, duration=230.0)
        r3 = self._make_route(3, severe=0.0, high=10.0, avg=1.5, duration=210.0)

        res = recommend_routes([r1, r2, r3])
        self.assertEqual(res["recommended_route_index"], 2)

    def test_priority_4_shortest_travel_time_tiebreaker(self):
        r1 = self._make_route(1, severe=0.0, high=10.0, avg=1.4, duration=240.0)
        r2 = self._make_route(2, severe=0.0, high=10.0, avg=1.4, duration=205.0)
        r3 = self._make_route(3, severe=0.0, high=10.0, avg=1.4, duration=220.0)

        res = recommend_routes([r1, r2, r3])
        self.assertEqual(res["recommended_route_index"], 2)

    def test_no_travel_route_excluded_even_if_shorter(self):
        r1 = self._make_route(1, severe=0.0, high=0.0, avg=1.2, duration=180.0, no_travel_cp=1)
        r2 = self._make_route(2, severe=10.0, high=10.0, avg=2.0, duration=260.0, no_travel_cp=0)
        r3 = self._make_route(3, severe=20.0, high=10.0, avg=2.3, duration=240.0, no_travel_cp=0)

        res = recommend_routes([r1, r2, r3])
        self.assertFalse(res["no_safe_route"])
        self.assertEqual(res["recommended_route_index"], 2)
        self.assertEqual(r1["recommendation_status"], "UNSAFE")
        self.assertFalse(r1["is_recommended"])

    def test_all_routes_no_travel_returns_warning_and_no_recommendation(self):
        r1 = self._make_route(1, no_travel_cp=1)
        r2 = self._make_route(2, no_travel_cp=2)
        r3 = self._make_route(3, no_travel_cp=1)

        res = recommend_routes([r1, r2, r3])
        self.assertTrue(res["no_safe_route"])
        self.assertIsNone(res["recommended_route_index"])
        self.assertEqual(res["recommendation_warning"], NO_SAFE_ROUTE_WARNING)
        self.assertTrue(all(not r["is_recommended"] for r in res["routes"]))
