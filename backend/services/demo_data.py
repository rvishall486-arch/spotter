"""Deterministic sample routes and weather forecasts for clearly-labelled Demo Mode."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from services.checkpoint_service import haversine_miles

DEMO_CITIES: List[Dict[str, Any]] = [
    {"name": "Chicago, IL", "display_name": "Chicago, Cook County, Illinois, United States", "lat": 41.8781, "lng": -87.6298},
    {"name": "Denver, CO", "display_name": "Denver, Colorado, United States", "lat": 39.7392, "lng": -104.9903},
    {"name": "Dallas, TX", "display_name": "Dallas, Dallas County, Texas, United States", "lat": 32.7767, "lng": -96.7970},
    {"name": "Atlanta, GA", "display_name": "Atlanta, Fulton County, Georgia, United States", "lat": 33.7490, "lng": -84.3880},
    {"name": "Seattle, WA", "display_name": "Seattle, King County, Washington, United States", "lat": 47.6062, "lng": -122.3321},
    {"name": "Salt Lake City, UT", "display_name": "Salt Lake City, Salt Lake County, Utah, United States", "lat": 40.7608, "lng": -111.8910},
    {"name": "Minneapolis, MN", "display_name": "Minneapolis, Hennepin County, Minnesota, United States", "lat": 44.9778, "lng": -93.2650},
    {"name": "Kansas City, MO", "display_name": "Kansas City, Jackson County, Missouri, United States", "lat": 39.0997, "lng": -94.5786},
    {"name": "Los Angeles, CA", "display_name": "Los Angeles, Los Angeles County, California, United States", "lat": 34.0522, "lng": -118.2437},
    {"name": "Phoenix, AZ", "display_name": "Phoenix, Maricopa County, Arizona, United States", "lat": 33.4484, "lng": -112.0740},
    {"name": "New York, NY", "display_name": "New York, New York, United States", "lat": 40.7128, "lng": -74.0060},
    {"name": "Columbus, OH", "display_name": "Columbus, Franklin County, Ohio, United States", "lat": 39.9612, "lng": -82.9988},
]


def search_demo_locations(query: str) -> List[Dict[str, Any]]:
    q = query.strip().lower()
    if not q:
        return DEMO_CITIES[:6]
    matches = [c for c in DEMO_CITIES if q in c["name"].lower() or q in c["display_name"].lower()]
    return matches[:6]


def resolve_demo_location(location_text: str) -> Optional[Dict[str, Any]]:
    q = location_text.strip().lower()
    for city in DEMO_CITIES:
        if q == city["name"].lower() or q in city["display_name"].lower() or city["name"].lower().startswith(q):
            return city
    return None


def _build_curved_corridor(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
    offset_factor: float,
    num_points: int = 36,
) -> List[List[float]]:
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    # Perpendicular vector
    perp_lat = -dlng
    perp_lng = dlat
    points: List[List[float]] = []
    for i in range(num_points + 1):
        t = i / num_points
        # Smooth arch peaking in middle
        arch = 4.0 * t * (1.0 - t) * offset_factor
        lat = lat1 + dlat * t + perp_lat * arch
        lng = lng1 + dlng * t + perp_lng * arch
        points.append([round(lat, 6), round(lng, 6)])
    return points


def generate_demo_routes(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> List[Dict[str, Any]]:
    """Generate 3 deterministic alternative corridor routes for Demo Mode."""
    straight_miles = max(45.0, haversine_miles(origin_lat, origin_lng, dest_lat, dest_lng))

    specs = [
        (1, "Route 1 (Direct Interstate Corridor)", 0.03, 1.12, 58.0),
        (2, "Route 2 (Northern Weather-Avoidance Corridor)", 0.14, 1.21, 56.0),
        (3, "Route 3 (Southern Freight Bypass)", -0.11, 1.18, 57.0),
    ]

    routes: List[Dict[str, Any]] = []
    for idx, name, arch, road_factor, avg_mph in specs:
        dist = round(straight_miles * road_factor, 2)
        duration = round((dist / avg_mph) * 60.0, 1)
        geom = _build_curved_corridor(origin_lat, origin_lng, dest_lat, dest_lng, arch)
        routes.append(
            {
                "route_index": idx,
                "route_name": name,
                "distance": dist,
                "duration": duration,
                "geometry": geom,
            }
        )
    return routes


def get_demo_weather_series(
    lat: float,
    lng: float,
    base_time: datetime,
    route_index: int = 1,
) -> Dict[str, Any]:
    """
    Generate deterministic hourly sample forecasts (0-48h from base_time) for Demo Mode.
    Note: Route 1 intentionally passes through stronger crosswinds in the mid-corridor
    so the recommendation engine and load rules can be demonstrated realistically.
    """
    utc_base = base_time.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    hourly: List[Dict[str, Any]] = []

    coord_seed = abs(round((lat * 13.7 + lng * 7.3) % 10.0, 2))
    for offset in range(0, 52):
        ts = utc_base + timedelta(hours=offset)
        wave = ((offset + int(coord_seed)) % 12) / 11.0

        if route_index == 1:
            wind = round(26.0 + 18.0 * wave + (coord_seed % 5), 1)
            rain = round(0.18 + 0.34 * wave, 2)
            snow = round(0.2 if lat > 42.0 and wave > 0.6 else 0.0, 2)
            temp = round(36.0 + 10.0 * (1.0 - wave), 1)
        elif route_index == 2:
            wind = round(14.0 + 10.0 * wave, 1)
            rain = round(0.03 + 0.08 * wave, 2)
            snow = 0.0
            temp = round(44.0 + 8.0 * (1.0 - wave), 1)
        else:
            wind = round(20.0 + 14.0 * wave, 1)
            rain = round(0.12 + 0.22 * wave, 2)
            snow = round(0.4 * wave if lat > 43.0 else 0.0, 2)
            temp = round(40.0 + 9.0 * (1.0 - wave), 1)

        cond = "Sample Clear"
        if snow >= 0.5:
            cond = "Sample Snow"
        elif rain >= 0.25:
            cond = "Sample Heavy Rain"
        elif wind >= 35:
            cond = "Sample High Crosswinds"
        elif rain >= 0.10:
            cond = "Sample Light Rain"

        hourly.append(
            {
                "time": ts.isoformat(),
                "wind_speed": wind,
                "rain_intensity": rain,
                "snow_intensity": snow,
                "temperature_f": temp,
                "weather_condition": cond,
            }
        )

    return {
        "source": "DEMO_SAMPLE_DATA",
        "is_demo": True,
        "hourly": hourly,
    }
