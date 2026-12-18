"""Checkpoint sampling and ETA calculation along route geometries."""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Sequence, Tuple

EARTH_RADIUS_MILES = 3958.7613


@dataclass(frozen=True)
class SampledCheckpoint:
    checkpoint_number: int
    latitude: float
    longitude: float
    distance_from_origin: float
    segment_miles: float
    estimated_arrival_time: datetime


def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in miles between two (lat, lng) points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)

    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_MILES * c


def compute_cumulative_distances(geometry: Sequence[Sequence[float]]) -> List[float]:
    """Return cumulative Haversine distances in miles for each vertex in geometry."""
    if not geometry:
        return []
    distances = [0.0]
    for idx in range(1, len(geometry)):
        prev_lat, prev_lng = float(geometry[idx - 1][0]), float(geometry[idx - 1][1])
        curr_lat, curr_lng = float(geometry[idx][0]), float(geometry[idx][1])
        step = haversine_miles(prev_lat, prev_lng, curr_lat, curr_lng)
        distances.append(distances[-1] + step)
    return distances


def interpolate_point_at_fraction(
    geometry: Sequence[Sequence[float]],
    cumulative_geom_miles: Sequence[float],
    fraction: float,
) -> Tuple[float, float]:
    """Interpolate (lat, lng) along geometry at a normalized fraction [0, 1]."""
    if not geometry:
        raise ValueError("Route geometry must not be empty.")
    if len(geometry) == 1 or cumulative_geom_miles[-1] <= 0:
        return float(geometry[0][0]), float(geometry[0][1])

    clamped = max(0.0, min(1.0, fraction))
    total_geom = cumulative_geom_miles[-1]
    target_dist = clamped * total_geom

    for idx in range(1, len(cumulative_geom_miles)):
        d0 = cumulative_geom_miles[idx - 1]
        d1 = cumulative_geom_miles[idx]
        if d1 >= target_dist:
            span = d1 - d0
            local_t = 0.0 if span <= 1e-9 else (target_dist - d0) / span
            lat0, lng0 = float(geometry[idx - 1][0]), float(geometry[idx - 1][1])
            lat1, lng1 = float(geometry[idx][0]), float(geometry[idx][1])
            lat = lat0 + (lat1 - lat0) * local_t
            lng = lng0 + (lng1 - lng0) * local_t
            return round(lat, 6), round(lng, 6)

    return round(float(geometry[-1][0]), 6), round(float(geometry[-1][1]), 6)


def generate_checkpoints(
    *,
    geometry: Sequence[Sequence[float]],
    total_distance_miles: float,
    total_duration_minutes: float,
    departure_datetime: datetime,
    interval_miles: int,
) -> List[SampledCheckpoint]:
    """
    Sample weather checkpoints every `interval_miles` (10, 25, or 50 miles) along a route.

    Includes origin (0.0 mi), every interval multiple strictly less than total_distance_miles,
    and destination (total_distance_miles) if > 0.5 miles beyond the last interval point.
    Segment miles are computed via midpoint Voronoi boundaries so that the sum of
    segment_miles equals total_distance_miles exactly.
    """
    if not geometry:
        raise ValueError("Cannot generate checkpoints from empty route geometry.")
    if interval_miles not in (10, 25, 50):
        raise ValueError("Checkpoint interval must be 10, 25, or 50 miles.")
    if total_distance_miles < 0:
        raise ValueError("Total route distance cannot be negative.")
    if total_duration_minutes < 0:
        raise ValueError("Total duration cannot be negative.")

    cumulative_geom = compute_cumulative_distances(geometry)
    safe_total_distance = total_distance_miles if total_distance_miles > 0 else max(cumulative_geom[-1], 0.01)

    sample_distances: List[float] = [0.0]
    current = float(interval_miles)
    while current < safe_total_distance - 0.5:
        sample_distances.append(round(current, 2))
        current += float(interval_miles)

    if safe_total_distance > 0.5:
        sample_distances.append(round(safe_total_distance, 2))

    # Compute Voronoi segment lengths so sum(segment_miles) == safe_total_distance
    segment_lengths: List[float] = []
    if len(sample_distances) == 1:
        segment_lengths.append(round(safe_total_distance, 2))
    else:
        for i, dist in enumerate(sample_distances):
            left_bound = 0.0 if i == 0 else (sample_distances[i - 1] + dist) / 2.0
            right_bound = (
                safe_total_distance
                if i == len(sample_distances) - 1
                else (dist + sample_distances[i + 1]) / 2.0
            )
            segment_lengths.append(round(max(0.0, right_bound - left_bound), 3))

    checkpoints: List[SampledCheckpoint] = []
    for idx, dist in enumerate(sample_distances, start=1):
        fraction = 0.0 if safe_total_distance <= 0 else dist / safe_total_distance
        lat, lng = interpolate_point_at_fraction(geometry, cumulative_geom, fraction)
        eta_seconds = (total_duration_minutes * 60.0) * fraction
        eta = departure_datetime + timedelta(seconds=round(eta_seconds))
        checkpoints.append(
            SampledCheckpoint(
                checkpoint_number=idx,
                latitude=lat,
                longitude=lng,
                distance_from_origin=round(dist, 2),
                segment_miles=segment_lengths[idx - 1],
                estimated_arrival_time=eta,
            )
        )

    return checkpoints
