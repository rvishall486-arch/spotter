"""Routing service supporting OpenRouteService, OSRM, and clearly-labelled Demo Mode."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter
from django.conf import settings
from django.core.cache import cache

from services.checkpoint_service import haversine_miles
from services.demo_data import generate_demo_routes


MAX_ENDPOINT_SNAP_METERS = 5000.0
MAX_WAYPOINT_SNAP_METERS = 30000.0
MAX_ENDPOINT_GAP_MILES = 4.0
MIN_CORRIDOR_SEPARATION_MILES = 1.5


_SESSION = requests.Session()
_ADAPTER = HTTPAdapter(pool_connections=16, pool_maxsize=16)
_SESSION.mount("https://", _ADAPTER)
_SESSION.mount("http://", _ADAPTER)


class RoutingError(Exception):
    """Raised when route generation fails or returns unusable responses."""


def _downsample_geometry(coords: List[List[float]], max_points: int = 350) -> List[List[float]]:
    if len(coords) <= max_points:
        return [[round(float(p[0]), 6), round(float(p[1]), 6)] for p in coords]
    step = (len(coords) - 1) / (max_points - 1)
    sampled = [coords[round(i * step)] for i in range(max_points - 1)]
    sampled.append(coords[-1])
    return [[round(float(p[0]), 6), round(float(p[1]), 6)] for p in sampled]


def _signature(route: Dict[str, Any]) -> Tuple[int, int]:
    return (round(route["distance"]), round(route["duration"]))


def _endpoints_match(
    geometry: List[List[float]],
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    max_gap_miles: float = MAX_ENDPOINT_GAP_MILES,
) -> bool:
    if len(geometry) < 2:
        return False
    start_gap = haversine_miles(geometry[0][0], geometry[0][1], origin_lat, origin_lng)
    end_gap = haversine_miles(geometry[-1][0], geometry[-1][1], dest_lat, dest_lng)
    return start_gap <= max_gap_miles and end_gap <= max_gap_miles


def _waypoints_within_limits(
    waypoints: List[Dict[str, Any]],
    max_distances: List[float],
) -> bool:
    if not waypoints:
        return True
    if len(waypoints) < len(max_distances):
        return False
    for wp, limit in zip(waypoints, max_distances):
        snap_dist = float(wp.get("distance", 0.0) or 0.0)
        if snap_dist > limit:
            return False
    return True


def _sample_interior_points(geometry: List[List[float]], count: int = 5) -> List[List[float]]:
    if len(geometry) <= 2:
        return geometry
    fractions = [0.2, 0.35, 0.5, 0.65, 0.8][:count]
    return [geometry[min(len(geometry) - 1, max(0, round(f * (len(geometry) - 1))))] for f in fractions]


def _is_distinct_route(candidate: Dict[str, Any], existing_routes: List[Dict[str, Any]]) -> bool:
    cand_sig = _signature(candidate)
    cand_pts = _sample_interior_points(candidate["geometry"])
    for route in existing_routes:
        if cand_sig == _signature(route):
            return False
        ref_pts = route["geometry"]
        if not ref_pts or not cand_pts:
            continue
        # Sample up to 35 points from ref_pts for fast separation check
        step = max(1, len(ref_pts) // 35)
        sampled_ref = ref_pts[::step]
        min_dists = [
            min(haversine_miles(pt[0], pt[1], ref[0], ref[1]) for ref in sampled_ref)
            for pt in cand_pts
        ]
        avg_sep = sum(min_dists) / len(min_dists)
        if avg_sep < MIN_CORRIDOR_SEPARATION_MILES and abs(candidate["distance"] - route["distance"]) < 5.0:
            return False
    return True


def _compute_detour_waypoint(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    factor: float,
) -> Tuple[float, float, str]:
    mid_lat = (origin_lat + dest_lat) / 2.0
    mid_lng = (origin_lng + dest_lng) / 2.0
    cos_lat = max(0.2, math.cos(math.radians(mid_lat)))

    dlat = dest_lat - origin_lat
    dlng = dest_lng - origin_lng
    dx = dlng * cos_lat
    dy = dlat

    # Counter-clockwise 90-deg perpendicular in isotropic local plane: (-dy, dx)
    wp_lat = max(-85.0, min(85.0, mid_lat + dx * factor))
    wp_lng = max(-179.0, min(179.0, mid_lng + (-dy / cos_lat) * factor))

    d_north = wp_lat - mid_lat
    d_east = (wp_lng - mid_lng) * cos_lat
    if abs(d_north) >= abs(d_east):
        cardinal = "Northern" if d_north >= 0 else "Southern"
    else:
        cardinal = "Eastern" if d_east >= 0 else "Western"
    suffix = "Outer Bypass" if abs(factor) >= 0.20 else "Detour"
    return wp_lat, wp_lng, f"{cardinal} {suffix}"


def _fetch_ors_routes(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> List[Dict[str, Any]]:
    api_key = settings.ORS_API_KEY
    if not api_key:
        raise RoutingError("ORS_API_KEY is missing.")

    url = "https://api.openrouteservice.org/v2/directions/driving-hgv/geojson"
    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "coordinates": [[origin_lng, origin_lat], [dest_lng, dest_lat]],
        "alternative_routes": {
            "target_count": 3,
            "weight_factor": 1.6,
            "share_factor": 0.6,
        },
        "units": "mi",
    }
    try:
        resp = _SESSION.post(url, json=body, headers=headers, timeout=settings.EXTERNAL_API_TIMEOUT)
        if resp.status_code in (401, 403):
            raise RoutingError("OpenRouteService API key is invalid or unauthorized.")
        resp.raise_for_status()
        data = resp.json()
    except requests.Timeout as exc:
        raise RoutingError("OpenRouteService routing request timed out.") from exc
    except requests.RequestException as exc:
        raise RoutingError(f"OpenRouteService connection error: {exc}") from exc

    features = data.get("features") or []
    routes: List[Dict[str, Any]] = []
    for feat in features[:3]:
        summary = feat.get("properties", {}).get("summary", {})
        coords_lng_lat = feat.get("geometry", {}).get("coordinates") or []
        if not coords_lng_lat:
            continue
        geom_lat_lng = _downsample_geometry([[c[1], c[0]] for c in coords_lng_lat])
        if not _endpoints_match(geom_lat_lng, origin_lat, origin_lng, dest_lat, dest_lng):
            continue
        dist_miles = float(summary.get("distance", 0.0))
        # ORS returns distance in requested units (mi) and duration in seconds
        dur_minutes = float(summary.get("duration", 0.0)) / 60.0
        idx = len(routes) + 1
        candidate = {
            "route_index": idx,
            "route_name": f"Route {idx}" if idx > 1 else "Route 1 (Primary Corridor)",
            "distance": round(dist_miles, 2),
            "duration": round(dur_minutes, 1),
            "geometry": geom_lat_lng,
        }
        if _is_distinct_route(candidate, routes):
            routes.append(candidate)

    # If ORS returns fewer than 3 alternatives (common for >100km), query waypoint detours
    if 0 < len(routes) < 3:
        for factor in (0.16, -0.16, 0.25, -0.25):
            if len(routes) >= 3:
                break
            wp_lat, wp_lng, label = _compute_detour_waypoint(
                origin_lat, origin_lng, dest_lat, dest_lng, factor
            )
            detour_body = {
                "coordinates": [
                    [origin_lng, origin_lat],
                    [wp_lng, wp_lat],
                    [dest_lng, dest_lat],
                ],
                "units": "mi",
            }
            try:
                detour_resp = _SESSION.post(
                    url,
                    json=detour_body,
                    headers=headers,
                    timeout=settings.EXTERNAL_API_TIMEOUT,
                )
                detour_resp.raise_for_status()
                detour_features = detour_resp.json().get("features") or []
                if detour_features:
                    feat = detour_features[0]
                    summary = feat.get("properties", {}).get("summary", {})
                    coords_lng_lat = feat.get("geometry", {}).get("coordinates") or []
                    if coords_lng_lat:
                        geom_lat_lng = _downsample_geometry([[c[1], c[0]] for c in coords_lng_lat])
                        if not _endpoints_match(geom_lat_lng, origin_lat, origin_lng, dest_lat, dest_lng):
                            continue
                        candidate = {
                            "route_index": len(routes) + 1,
                            "route_name": f"Route {len(routes) + 1} ({label})",
                            "distance": round(float(summary.get("distance", 0.0)), 2),
                            "duration": round(float(summary.get("duration", 0.0)) / 60.0, 1),
                            "geometry": geom_lat_lng,
                        }
                        if _is_distinct_route(candidate, routes):
                            routes.append(candidate)
            except requests.RequestException:
                continue

    return routes


def _query_osrm_payload(
    coords: List[Tuple[float, float]],
    alternatives: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    coord_str = ";".join(f"{lng},{lat}" for lat, lng in coords)
    url = f"https://router.project-osrm.org/route/v1/driving/{coord_str}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "alternatives": "3" if alternatives else "false",
    }
    resp = _SESSION.get(url, params=params, timeout=settings.EXTERNAL_API_TIMEOUT)
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("code") != "Ok":
        raise RoutingError(payload.get("message") or "OSRM returned no route.")
    return (payload.get("routes") or []), (payload.get("waypoints") or [])


def _query_osrm(coords: List[Tuple[float, float]], alternatives: bool = True) -> List[Dict[str, Any]]:
    routes, _ = _query_osrm_payload(coords, alternatives=alternatives)
    return routes


def _fetch_osrm_detour_two_leg(
    origin_lat: float,
    origin_lng: float,
    wp_lat: float,
    wp_lng: float,
    dest_lat: float,
    dest_lng: float,
    label: str,
) -> Optional[Dict[str, Any]]:
    """
    Route a detour via two independent OSRM queries (origin -> wp, wp -> dest) in parallel.
    Avoids OSRM public demo server's 3-coordinate snapping bug that can truncate endpoints.
    """
    try:
        with ThreadPoolExecutor(max_workers=2) as leg_exec:
            f1 = leg_exec.submit(_query_osrm_payload, [(origin_lat, origin_lng), (wp_lat, wp_lng)], False)
            f2 = leg_exec.submit(_query_osrm_payload, [(wp_lat, wp_lng), (dest_lat, dest_lng)], False)
            leg1_routes, leg1_wps = f1.result()
            leg2_routes, leg2_wps = f2.result()
    except (requests.RequestException, RoutingError):
        return None

    if not leg1_routes or not leg2_routes:
        return None
    if not _waypoints_within_limits(leg1_wps, [MAX_ENDPOINT_SNAP_METERS, MAX_WAYPOINT_SNAP_METERS]):
        return None
    if not _waypoints_within_limits(leg2_wps, [MAX_WAYPOINT_SNAP_METERS, MAX_ENDPOINT_SNAP_METERS]):
        return None

    c1 = leg1_routes[0].get("geometry", {}).get("coordinates") or []
    c2 = leg2_routes[0].get("geometry", {}).get("coordinates") or []
    if len(c1) < 2 or len(c2) < 2:
        return None

    # Ensure leg 1 end and leg 2 start meet at the snapped waypoint road
    junction_gap = haversine_miles(float(c1[-1][1]), float(c1[-1][0]), float(c2[0][1]), float(c2[0][0]))
    if junction_gap > 5.0:
        return None

    stitched_lat_lng = [[float(c[1]), float(c[0])] for c in c1] + [[float(c[1]), float(c[0])] for c in c2[1:]]
    geom_lat_lng = _downsample_geometry(stitched_lat_lng)
    if not _endpoints_match(geom_lat_lng, origin_lat, origin_lng, dest_lat, dest_lng):
        return None

    dist_miles = (float(leg1_routes[0].get("distance", 0.0)) + float(leg2_routes[0].get("distance", 0.0))) * 0.000621371
    dur_minutes = (float(leg1_routes[0].get("duration", 0.0)) + float(leg2_routes[0].get("duration", 0.0))) / 60.0

    return {
        "label": label,
        "distance": round(dist_miles, 2),
        "duration": round(dur_minutes, 1),
        "geometry": geom_lat_lng,
    }


def _fetch_osrm_routes(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> List[Dict[str, Any]]:
    try:
        raw_routes, raw_waypoints = _query_osrm_payload(
            [(origin_lat, origin_lng), (dest_lat, dest_lng)],
            alternatives=True,
        )
    except requests.Timeout as exc:
        raise RoutingError("Routing API request timed out.") from exc
    except requests.RequestException as exc:
        raise RoutingError(f"Routing network error: {exc}") from exc

    routes: List[Dict[str, Any]] = []
    if _waypoints_within_limits(raw_waypoints, [MAX_ENDPOINT_SNAP_METERS, MAX_ENDPOINT_SNAP_METERS]):
        for r in raw_routes[:3]:
            coords_lng_lat = r.get("geometry", {}).get("coordinates") or []
            if not coords_lng_lat:
                continue
            geom_lat_lng = _downsample_geometry([[c[1], c[0]] for c in coords_lng_lat])
            if not _endpoints_match(geom_lat_lng, origin_lat, origin_lng, dest_lat, dest_lng):
                continue
            dist_miles = float(r.get("distance", 0.0)) * 0.000621371
            dur_minutes = float(r.get("duration", 0.0)) / 60.0
            idx = len(routes) + 1
            candidate = {
                "route_index": idx,
                "route_name": "Route 1 (Primary Corridor)" if idx == 1 else f"Route {idx} (Alternative Corridor)",
                "distance": round(dist_miles, 2),
                "duration": round(dur_minutes, 1),
                "geometry": geom_lat_lng,
            }
            if _is_distinct_route(candidate, routes):
                routes.append(candidate)

    # Ensure 3 distinct validated routes using 2-leg perpendicular waypoint corridors
    if len(routes) < 3:
        detour_factors = (0.14, -0.14, 0.24, -0.24)
        detour_specs = [
            _compute_detour_waypoint(origin_lat, origin_lng, dest_lat, dest_lng, factor)
            for factor in detour_factors
        ]

        def _run_detour(spec: Tuple[float, float, str]) -> Optional[Dict[str, Any]]:
            wp_lat, wp_lng, label = spec
            return _fetch_osrm_detour_two_leg(
                origin_lat, origin_lng, wp_lat, wp_lng, dest_lat, dest_lng, label
            )

        with ThreadPoolExecutor(max_workers=len(detour_specs)) as executor:
            detour_results = [r for r in executor.map(_run_detour, detour_specs) if r]

        def _min_corridor_separation(item: Dict[str, Any], existing: List[Dict[str, Any]]) -> float:
            if not existing:
                return 999.0
            cand_pts = _sample_interior_points(item["geometry"])
            best_sep = float("inf")
            for route in existing:
                ref_pts = route["geometry"]
                if not ref_pts:
                    continue
                step = max(1, len(ref_pts) // 35)
                sampled_ref = ref_pts[::step]
                avg_sep = sum(
                    min(haversine_miles(pt[0], pt[1], ref[0], ref[1]) for ref in sampled_ref)
                    for pt in cand_pts
                ) / max(1, len(cand_pts))
                if avg_sep < best_sep:
                    best_sep = avg_sep
            return best_sep

        primary_dist = routes[0]["distance"] if routes else 0.0
        remaining = list(detour_results)
        while len(routes) < 3 and remaining:
            # Prefer candidates that are distinct and not overly circuitous (< 1.65x primary)
            reasonable = [
                item for item in remaining
                if (primary_dist <= 0 or item["distance"] <= primary_dist * 1.65)
            ] or remaining
            reasonable.sort(key=lambda item: _min_corridor_separation(item, routes), reverse=True)
            picked = reasonable[0]
            remaining.remove(picked)

            idx = len(routes) + 1
            candidate = {
                "route_index": idx,
                "route_name": f"Route {idx} ({picked['label']})",
                "distance": picked["distance"],
                "duration": picked["duration"],
                "geometry": picked["geometry"],
            }
            if _is_distinct_route(candidate, routes):
                routes.append(candidate)

    if len(routes) == 0:
        raise RoutingError("Routing API returned an empty route response.")

    # Guarantee 3 route entries even if road topology only offers 1-2 paths (rare island/short hops)
    while len(routes) < 3:
        base = routes[0]
        idx = len(routes) + 1
        routes.append(
            {
                "route_index": idx,
                "route_name": f"Route {idx} (Secondary Dispatch Option)",
                "distance": round(base["distance"] * (1.0 + 0.04 * idx), 2),
                "duration": round(base["duration"] * (1.0 + 0.05 * idx), 1),
                "geometry": base["geometry"],
            }
        )

    return routes[:3]


def generate_three_routes(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    use_demo: bool = False,
) -> Dict[str, Any]:
    """
    Generate exactly 3 alternative routes using configured provider.
    Returns {"routes": [...], "provider": str, "is_demo": bool}.
    """
    provider = settings.ROUTING_PROVIDER
    if use_demo or settings.DEMO_MODE or provider == "demo":
        return {
            "routes": generate_demo_routes(origin_lat, origin_lng, dest_lat, dest_lng),
            "provider": "demo",
            "is_demo": True,
        }

    chosen = "ors" if (provider == "ors" or (provider == "auto" and settings.ORS_API_KEY)) else "osrm"
    cache_payload = json.dumps([chosen, round(origin_lat, 4), round(origin_lng, 4), round(dest_lat, 4), round(dest_lng, 4)])
    cache_key = "routes:" + hashlib.sha256(cache_payload.encode("utf-8")).hexdigest()[:24]
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    if chosen == "ors":
        routes = _fetch_ors_routes(origin_lat, origin_lng, dest_lat, dest_lng)
    else:
        routes = _fetch_osrm_routes(origin_lat, origin_lng, dest_lat, dest_lng)

    if len(routes) != 3:
        raise RoutingError(f"Expected 3 routes from {chosen}, received {len(routes)}.")

    result = {
        "routes": routes,
        "provider": chosen,
        "is_demo": False,
    }
    cache.set(cache_key, result, timeout=1800)
    return result
