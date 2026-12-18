from unittest.mock import patch

from django.test import SimpleTestCase

from services.checkpoint_service import haversine_miles
from services.routing_service import (
    _compute_detour_waypoint,
    _endpoints_match,
    _fetch_osrm_routes,
    _waypoints_within_limits,
)


class RoutingServiceTests(SimpleTestCase):
    def test_endpoint_and_snap_validation_rejects_truncated_route(self):
        origin = (11.0018, 76.9628)
        dest = (13.0801, 80.2808)
        truncated_geom = [[11.0017, 76.9628], [11.8726, 79.8204]]  # Ends at Puducherry, 88 mi short

        self.assertFalse(_endpoints_match(truncated_geom, origin[0], origin[1], dest[0], dest[1]))
        self.assertFalse(
            _waypoints_within_limits(
                [{"distance": 15.8}, {"distance": 142644.3}],
                [5000.0, 5000.0],
            )
        )

    def test_compute_detour_waypoint_cardinal_labels(self):
        # Eastbound corridor: positive factor -> Northern, negative -> Southern
        wp_lat_n, _, label_n = _compute_detour_waypoint(11.0, 77.0, 13.0, 80.3, 0.14)
        wp_lat_s, _, label_s = _compute_detour_waypoint(11.0, 77.0, 13.0, 80.3, -0.14)
        self.assertGreater(wp_lat_n, 12.0)
        self.assertLess(wp_lat_s, 12.0)
        self.assertIn("Northern", label_n)
        self.assertIn("Southern", label_s)

    @patch("services.routing_service._query_osrm_payload")
    def test_osrm_two_leg_detour_builds_three_complete_routes(self, mock_query):
        origin = (11.0018, 76.9628)
        dest = (13.0801, 80.2808)

        def fake_osrm(coords, alternatives=True):
            if alternatives:
                # Return 2 direct routes
                return (
                    [
                        {
                            "distance": 505400.0,
                            "duration": 23100.0,
                            "geometry": {
                                "coordinates": [
                                    [76.9628, 11.0017],
                                    [78.4711, 12.0300],
                                    [80.2809, 13.0802],
                                ]
                            },
                        },
                        {
                            "distance": 544300.0,
                            "duration": 25400.0,
                            "geometry": {
                                "coordinates": [
                                    [76.9628, 11.0017],
                                    [78.3265, 12.6631],
                                    [80.2809, 13.0802],
                                ]
                            },
                        },
                    ],
                    [{"distance": 15.0}, {"distance": 16.0}],
                )

            # 2-leg query: origin -> wp or wp -> dest
            (lat1, lng1), (lat2, lng2) = coords
            return (
                [
                    {
                        "distance": 265000.0,
                        "duration": 13500.0,
                        "geometry": {
                            "coordinates": [
                                [lng1, lat1],
                                [(lng1 + lng2) / 2.0, (lat1 + lat2) / 2.0],
                                [lng2, lat2],
                            ]
                        },
                    }
                ],
                [{"distance": 20.0}, {"distance": 25.0}],
            )

        mock_query.side_effect = fake_osrm
        routes = _fetch_osrm_routes(origin[0], origin[1], dest[0], dest[1])

        self.assertEqual(len(routes), 3)
        for r in routes:
            geom = r["geometry"]
            self.assertLessEqual(haversine_miles(geom[0][0], geom[0][1], origin[0], origin[1]), 1.0)
            self.assertLessEqual(haversine_miles(geom[-1][0], geom[-1][1], dest[0], dest[1]), 1.0)
