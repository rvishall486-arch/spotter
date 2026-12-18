from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from services.checkpoint_service import generate_checkpoints


class CheckpointServiceTests(SimpleTestCase):
    def setUp(self):
        self.geometry = [
            [41.8781, -87.6298],
            [41.5000, -90.5000],
            [41.2565, -95.9345],
        ]
        self.departure = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)

    def test_checkpoints_at_25_mile_interval_and_eta_calculation(self):
        cps = generate_checkpoints(
            geometry=self.geometry,
            total_distance_miles=100.0,
            total_duration_minutes=120.0,
            departure_datetime=self.departure,
            interval_miles=25,
        )
        distances = [cp.distance_from_origin for cp in cps]
        self.assertEqual(distances, [0.0, 25.0, 50.0, 75.0, 100.0])

        # Check ETAs: 120 minutes across 100 miles -> 30 min per 25 miles
        self.assertEqual(cps[0].estimated_arrival_time, self.departure)
        self.assertEqual(cps[1].estimated_arrival_time, self.departure + timedelta(minutes=30))
        self.assertEqual(cps[2].estimated_arrival_time, self.departure + timedelta(minutes=60))
        self.assertEqual(cps[4].estimated_arrival_time, self.departure + timedelta(minutes=120))

        # Segment miles sum equals total route distance
        self.assertAlmostEqual(sum(cp.segment_miles for cp in cps), 100.0, places=2)

    def test_checkpoints_at_10_and_50_mile_intervals(self):
        cps_10 = generate_checkpoints(
            geometry=self.geometry,
            total_distance_miles=35.0,
            total_duration_minutes=42.0,
            departure_datetime=self.departure,
            interval_miles=10,
        )
        self.assertEqual([cp.distance_from_origin for cp in cps_10], [0.0, 10.0, 20.0, 30.0, 35.0])

        cps_50 = generate_checkpoints(
            geometry=self.geometry,
            total_distance_miles=120.0,
            total_duration_minutes=120.0,
            departure_datetime=self.departure,
            interval_miles=50,
        )
        self.assertEqual([cp.distance_from_origin for cp in cps_50], [0.0, 50.0, 100.0, 120.0])

    def test_invalid_interval_rejected(self):
        with self.assertRaises(ValueError):
            generate_checkpoints(
                geometry=self.geometry,
                total_distance_miles=100.0,
                total_duration_minutes=120.0,
                departure_datetime=self.departure,
                interval_miles=15,
            )
