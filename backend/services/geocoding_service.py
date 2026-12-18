"""OpenStreetMap Nominatim geocoding and autocomplete service."""

import hashlib
from typing import Any, Dict, List, Optional

import requests
from django.conf import settings
from django.core.cache import cache

from services.demo_data import resolve_demo_location, search_demo_locations


class GeocodingError(Exception):
    """Raised when location lookup fails or yields no valid coordinates."""


def _cache_key(prefix: str, query: str) -> str:
    digest = hashlib.sha256(query.strip().lower().encode("utf-8")).hexdigest()[:24]
    return f"geocode:{prefix}:{digest}"


def autocomplete_locations(query: str, limit: int = 6, use_demo: bool = False) -> Dict[str, Any]:
    """Return location autocomplete candidates from Nominatim (or demo catalog in Demo Mode)."""
    cleaned = query.strip()
    if len(cleaned) < 2:
        return {"results": [], "is_demo": use_demo, "provider": "demo" if use_demo else "nominatim"}

    if use_demo or settings.DEMO_MODE or settings.ROUTING_PROVIDER == "demo":
        return {
            "results": search_demo_locations(cleaned)[:limit],
            "is_demo": True,
            "provider": "demo",
        }

    key = _cache_key("ac", f"{cleaned}:{limit}")
    cached = cache.get(key)
    if cached is not None:
        return cached

    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": cleaned,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": limit,
            },
            headers={"User-Agent": settings.NOMINATIM_USER_AGENT},
            timeout=settings.EXTERNAL_API_TIMEOUT,
        )
        resp.raise_for_status()
        raw = resp.json()
    except requests.RequestException as exc:
        raise GeocodingError(f"Geocoding service connection error: {exc}") from exc

    results = [
        {
            "name": item.get("name") or item.get("display_name", "").split(",")[0],
            "display_name": item.get("display_name", cleaned),
            "lat": float(item["lat"]),
            "lng": float(item["lon"]),
        }
        for item in raw
        if "lat" in item and "lon" in item
    ]
    payload = {"results": results, "is_demo": False, "provider": "nominatim"}
    cache.set(key, payload, timeout=86400)
    return payload


def geocode_location(
    location_text: str,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    use_demo: bool = False,
) -> Dict[str, Any]:
    """
    Resolve a location string (or pre-selected autocomplete coordinates) to lat/lng.
    """
    cleaned = location_text.strip()
    if not cleaned:
        raise GeocodingError("Location name cannot be empty.")

    if lat is not None and lng is not None:
        return {
            "name": cleaned,
            "display_name": cleaned,
            "lat": float(lat),
            "lng": float(lng),
            "is_demo": use_demo,
            "provider": "coordinates",
        }

    if use_demo or settings.DEMO_MODE or settings.ROUTING_PROVIDER == "demo":
        demo_match = resolve_demo_location(cleaned)
        if demo_match:
            return {**demo_match, "is_demo": True, "provider": "demo"}
        raise GeocodingError(
            f"Demo mode could not resolve '{cleaned}'. Try a major hub such as Chicago, IL; Denver, CO; Dallas, TX; Atlanta, GA; or Seattle, WA."
        )

    key = _cache_key("resolve", cleaned)
    cached = cache.get(key)
    if cached is not None:
        return cached

    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": cleaned,
                "format": "jsonv2",
                "limit": 1,
            },
            headers={"User-Agent": settings.NOMINATIM_USER_AGENT},
            timeout=settings.EXTERNAL_API_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.Timeout as exc:
        raise GeocodingError(f"Geocoding timed out for '{cleaned}'.") from exc
    except requests.RequestException as exc:
        raise GeocodingError(f"Geocoding network error for '{cleaned}': {exc}") from exc

    if not data:
        raise GeocodingError(f"Invalid or unrecognized location: '{cleaned}'. Please pick a valid city or address.")

    top = data[0]
    result = {
        "name": cleaned,
        "display_name": top.get("display_name", cleaned),
        "lat": float(top["lat"]),
        "lng": float(top["lon"]),
        "is_demo": False,
        "provider": "nominatim",
    }
    cache.set(key, result, timeout=86400)
    return result
