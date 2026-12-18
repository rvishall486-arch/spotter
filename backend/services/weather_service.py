"""Hourly weather forecast service (OpenWeatherMap, Open-Meteo, and Demo Mode)."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter
from django.conf import settings
from django.core.cache import cache

from services.demo_data import get_demo_weather_series


_SESSION = requests.Session()
_ADAPTER = HTTPAdapter(pool_connections=16, pool_maxsize=16)
_SESSION.mount("https://", _ADAPTER)
_SESSION.mount("http://", _ADAPTER)

OPEN_METEO_BATCH_SIZE = 40

WMO_WEATHER_CODES = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing Rime Fog",
    51: "Light Drizzle",
    53: "Moderate Drizzle",
    55: "Dense Drizzle",
    61: "Slight Rain",
    63: "Moderate Rain",
    65: "Heavy Rain",
    71: "Slight Snow",
    73: "Moderate Snow",
    75: "Heavy Snow",
    77: "Snow Grains",
    80: "Rain Showers",
    81: "Moderate Rain Showers",
    82: "Violent Rain Showers",
    85: "Slight Snow Showers",
    86: "Heavy Snow Showers",
    95: "Thunderstorm",
    96: "Thunderstorm w/ Hail",
    99: "Severe Thunderstorm",
}

MM_TO_INCHES = 0.0393701
MPS_TO_MPH = 2.23694


class WeatherServiceError(Exception):
    """Raised when weather provider fails catastrophically."""


def _coord_bucket(lat: float, lng: float) -> Tuple[float, float]:
    # ~10-mile spatial bucket to cache nearby checkpoint forecasts cleanly
    return (round(lat * 6.0) / 6.0, round(lng * 6.0) / 6.0)


def _active_provider(use_demo: bool = False) -> str:
    if use_demo or settings.DEMO_MODE or settings.WEATHER_PROVIDER == "demo":
        return "demo"
    if settings.WEATHER_PROVIDER == "openweathermap":
        if not settings.OPENWEATHER_API_KEY:
            raise WeatherServiceError("OPENWEATHER_API_KEY is missing.")
        return "openweathermap"
    if settings.WEATHER_PROVIDER == "open_meteo":
        return "open_meteo"
    if settings.OPENWEATHER_API_KEY:
        return "openweathermap"
    return "open_meteo"


def _parse_open_meteo_item(data: Dict[str, Any]) -> Dict[str, Any]:
    hourly_block = data.get("hourly") or {}
    times = hourly_block.get("time") or []
    winds = hourly_block.get("wind_speed_10m") or []
    rains = hourly_block.get("rain") or []
    snows = hourly_block.get("snowfall") or []
    temps = hourly_block.get("temperature_2m") or []
    codes = hourly_block.get("weather_code") or []

    series: List[Dict[str, Any]] = []
    for i, t_str in enumerate(times):
        # Open-Meteo returns ISO strings without offset when timezone=UTC
        dt = datetime.fromisoformat(t_str).replace(tzinfo=timezone.utc)
        code = int(codes[i]) if i < len(codes) and codes[i] is not None else 0
        series.append(
            {
                "time": dt.isoformat(),
                "wind_speed": round(float(winds[i] or 0.0), 1) if i < len(winds) else 0.0,
                "rain_intensity": round(float(rains[i] or 0.0), 3) if i < len(rains) else 0.0,
                "snow_intensity": round(float(snows[i] or 0.0), 3) if i < len(snows) else 0.0,
                "temperature_f": round(float(temps[i]), 1) if i < len(temps) and temps[i] is not None else None,
                "weather_condition": WMO_WEATHER_CODES.get(code, "Forecast"),
            }
        )

    return {"source": "open_meteo", "is_demo": False, "hourly": series}


def _fetch_open_meteo_batch(buckets: List[Tuple[float, float]]) -> Dict[Tuple[float, float], Dict[str, Any]]:
    if not buckets:
        return {}

    resp = _SESSION.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": ",".join(str(b[0]) for b in buckets),
            "longitude": ",".join(str(b[1]) for b in buckets),
            "hourly": "temperature_2m,rain,snowfall,wind_speed_10m,weather_code",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "temperature_unit": "fahrenheit",
            "forecast_days": 7,
            "timezone": "UTC",
        },
        timeout=settings.EXTERNAL_API_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()

    items = [data] if isinstance(data, dict) else data
    if not isinstance(items, list) or len(items) != len(buckets):
        raise WeatherServiceError("Unexpected Open-Meteo batch response structure.")

    results: Dict[Tuple[float, float], Dict[str, Any]] = {}
    for bkey, item in zip(buckets, items):
        payload = _parse_open_meteo_item(item)
        cache.set(f"wx:open_meteo:{bkey[0]}:{bkey[1]}", payload, timeout=900)
        results[bkey] = payload
    return results


def _fetch_open_meteo_hourly(lat: float, lng: float) -> Dict[str, Any]:
    b_lat, b_lng = _coord_bucket(lat, lng)
    cache_key = f"wx:open_meteo:{b_lat}:{b_lng}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    return _fetch_open_meteo_batch([(b_lat, b_lng)])[(b_lat, b_lng)]


def _fetch_openweathermap_hourly(lat: float, lng: float) -> Dict[str, Any]:
    b_lat, b_lng = _coord_bucket(lat, lng)
    cache_key = f"wx:owm:{b_lat}:{b_lng}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    api_key = settings.OPENWEATHER_API_KEY
    if not api_key:
        raise WeatherServiceError("OPENWEATHER_API_KEY is missing.")

    # Prefer One Call 3.0 (true 48h hourly) and fall back to /data/2.5/forecast (5-day / 3h)
    series: List[Dict[str, Any]] = []
    onecall_resp = _SESSION.get(
        "https://api.openweathermap.org/data/3.0/onecall",
        params={
            "lat": b_lat,
            "lon": b_lng,
            "appid": api_key,
            "units": "imperial",
            "exclude": "minutely,daily,alerts,current",
        },
        timeout=settings.EXTERNAL_API_TIMEOUT,
    )
    if onecall_resp.status_code == 200:
        data = onecall_resp.json()
        for item in data.get("hourly") or []:
            dt = datetime.fromtimestamp(int(item["dt"]), tz=timezone.utc)
            rain_mm = float((item.get("rain") or {}).get("1h", 0.0))
            snow_mm = float((item.get("snow") or {}).get("1h", 0.0))
            weather_desc = ((item.get("weather") or [{}])[0]).get("description", "Forecast").title()
            series.append(
                {
                    "time": dt.isoformat(),
                    "wind_speed": round(float(item.get("wind_speed", 0.0)), 1),
                    "rain_intensity": round(rain_mm * MM_TO_INCHES, 3),
                    "snow_intensity": round(snow_mm * MM_TO_INCHES, 3),
                    "temperature_f": round(float(item.get("temp", 0.0)), 1) if "temp" in item else None,
                    "weather_condition": weather_desc,
                }
            )
        payload = {"source": "openweathermap_onecall", "is_demo": False, "hourly": series}
        cache.set(cache_key, payload, timeout=900)
        return payload

    if onecall_resp.status_code in (401, 403):
        # Standard OWM key: use 5-day/3-hour forecast
        fc_resp = _SESSION.get(
            "https://api.openweathermap.org/data/2.5/forecast",
            params={"lat": b_lat, "lon": b_lng, "appid": api_key, "units": "imperial"},
            timeout=settings.EXTERNAL_API_TIMEOUT,
        )
        if fc_resp.status_code in (401, 403):
            raise WeatherServiceError("OpenWeatherMap API key is invalid or unauthorized.")
        fc_resp.raise_for_status()
        fc_data = fc_resp.json()
        for item in fc_data.get("list") or []:
            dt = datetime.fromtimestamp(int(item["dt"]), tz=timezone.utc)
            rain_3h_mm = float((item.get("rain") or {}).get("3h", 0.0))
            snow_3h_mm = float((item.get("snow") or {}).get("3h", 0.0))
            weather_desc = ((item.get("weather") or [{}])[0]).get("description", "Forecast").title()
            series.append(
                {
                    "time": dt.isoformat(),
                    "wind_speed": round(float((item.get("wind") or {}).get("speed", 0.0)), 1),
                    "rain_intensity": round((rain_3h_mm / 3.0) * MM_TO_INCHES, 3),
                    "snow_intensity": round((snow_3h_mm / 3.0) * MM_TO_INCHES, 3),
                    "temperature_f": round(float((item.get("main") or {}).get("temp", 0.0)), 1),
                    "weather_condition": weather_desc,
                }
            )
        payload = {"source": "openweathermap_3h", "is_demo": False, "hourly": series, "step_hours": 3}
        cache.set(cache_key, payload, timeout=900)
        return payload

    onecall_resp.raise_for_status()
    raise WeatherServiceError("Unexpected OpenWeatherMap response.")


def _fetch_series_for_point(
    lat: float,
    lng: float,
    base_time: datetime,
    route_index: int,
    provider: str,
) -> Dict[str, Any]:
    if provider == "demo":
        return get_demo_weather_series(lat, lng, base_time=base_time, route_index=route_index)
    if provider == "openweathermap":
        return _fetch_openweathermap_hourly(lat, lng)
    return _fetch_open_meteo_hourly(lat, lng)


def match_forecast_at_time(
    series_payload: Dict[str, Any],
    target_time: datetime,
) -> Dict[str, Any]:
    """
    Find the forecast entry matching target_time without fabricating missing horizons.
    Allows up to 90 minutes tolerance for hourly series (or 180 minutes for 3-hour OWM series).
    """
    hourly = series_payload.get("hourly") or []
    source = series_payload.get("source", "unknown")
    is_demo = bool(series_payload.get("is_demo", False))
    max_delta_seconds = int(series_payload.get("step_hours", 1)) * 3600 + 1800

    if not hourly:
        return {
            "forecast_available": False,
            "forecast_source": source,
            "is_demo": is_demo,
            "forecast_note": "Weather provider returned no forecast time slots.",
            "wind_speed": None,
            "rain_intensity": None,
            "snow_intensity": None,
            "temperature_f": None,
            "weather_condition": "Unavailable",
        }

    target_utc = target_time.astimezone(timezone.utc)
    best_entry: Optional[Dict[str, Any]] = None
    best_delta = float("inf")

    for entry in hourly:
        entry_dt = datetime.fromisoformat(entry["time"]).astimezone(timezone.utc)
        delta = abs((entry_dt - target_utc).total_seconds())
        if delta < best_delta:
            best_delta = delta
            best_entry = entry

    if best_entry is None or best_delta > max_delta_seconds:
        return {
            "forecast_available": False,
            "forecast_source": source,
            "is_demo": is_demo,
            "forecast_note": (
                f"ETA ({target_utc.strftime('%Y-%m-%d %H:%M UTC')}) is outside the "
                f"available forecast horizon for {source}."
            ),
            "wind_speed": None,
            "rain_intensity": None,
            "snow_intensity": None,
            "temperature_f": None,
            "weather_condition": "Forecast Unavailable",
        }

    return {
        "forecast_available": True,
        "forecast_source": source,
        "is_demo": is_demo,
        "forecast_note": f"Matched forecast slot {best_entry['time']}",
        "wind_speed": best_entry["wind_speed"],
        "rain_intensity": best_entry["rain_intensity"],
        "snow_intensity": best_entry["snow_intensity"],
        "temperature_f": best_entry.get("temperature_f"),
        "weather_condition": best_entry.get("weather_condition", "Forecast"),
    }


def _fetch_series_for_buckets(
    unique_buckets: Dict[Tuple[float, float], Tuple[float, float]],
    base_time: datetime,
    route_index: int,
    provider: str,
) -> Tuple[Dict[Tuple[float, float], Dict[str, Any]], Dict[Tuple[float, float], str]]:
    """Fetch forecast series for deduplicated spatial buckets, batching Open-Meteo queries."""
    series_by_bucket: Dict[Tuple[float, float], Dict[str, Any]] = {}
    errors_by_bucket: Dict[Tuple[float, float], str] = {}

    if provider == "open_meteo":
        uncached: List[Tuple[float, float]] = []
        for bkey in unique_buckets:
            cached = cache.get(f"wx:open_meteo:{bkey[0]}:{bkey[1]}")
            if cached is not None:
                series_by_bucket[bkey] = cached
            else:
                uncached.append(bkey)

        chunks = [
            uncached[i : i + OPEN_METEO_BATCH_SIZE]
            for i in range(0, len(uncached), OPEN_METEO_BATCH_SIZE)
        ]
        if chunks:
            with ThreadPoolExecutor(max_workers=min(4, len(chunks))) as executor:
                futures = {
                    executor.submit(_fetch_open_meteo_batch, chunk): chunk
                    for chunk in chunks
                }
                for future in as_completed(futures):
                    chunk = futures[future]
                    try:
                        series_by_bucket.update(future.result())
                    except requests.Timeout:
                        for bkey in chunk:
                            errors_by_bucket[bkey] = "Weather API request timed out."
                    except requests.RequestException as exc:
                        for bkey in chunk:
                            errors_by_bucket[bkey] = f"Weather API connection error: {exc}"
                    except WeatherServiceError as exc:
                        for bkey in chunk:
                            errors_by_bucket[bkey] = str(exc)
        return series_by_bucket, errors_by_bucket

    def _worker(bucket_key: Tuple[float, float], coords: Tuple[float, float]):
        return bucket_key, _fetch_series_for_point(
            coords[0],
            coords[1],
            base_time=base_time,
            route_index=route_index,
            provider=provider,
        )

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {
            executor.submit(_worker, bkey, coords): bkey
            for bkey, coords in unique_buckets.items()
        }
        for future in as_completed(futures):
            bkey = futures[future]
            try:
                _, series = future.result()
                series_by_bucket[bkey] = series
            except requests.Timeout:
                errors_by_bucket[bkey] = "Weather API request timed out."
            except requests.RequestException as exc:
                errors_by_bucket[bkey] = f"Weather API connection error: {exc}"
            except WeatherServiceError as exc:
                errors_by_bucket[bkey] = str(exc)

    return series_by_bucket, errors_by_bucket


def fetch_forecasts_for_checkpoints(
    checkpoints: List[Dict[str, Any]],
    base_time: datetime,
    route_index: int = 1,
    use_demo: bool = False,
) -> Tuple[List[Dict[str, Any]], str, bool]:
    """
    Fetch weather forecasts concurrently for all checkpoints using spatial bucketing + caching.
    Returns (list_of_matched_forecasts_in_order, provider_name, is_demo).
    """
    provider = _active_provider(use_demo=use_demo)

    # Deduplicate spatial buckets to minimize external API calls
    unique_buckets: Dict[Tuple[float, float], Tuple[float, float]] = {}
    for cp in checkpoints:
        bucket = _coord_bucket(cp["latitude"], cp["longitude"])
        if bucket not in unique_buckets:
            unique_buckets[bucket] = (cp["latitude"], cp["longitude"])

    series_by_bucket, errors_by_bucket = _fetch_series_for_buckets(
        unique_buckets=unique_buckets,
        base_time=base_time,
        route_index=route_index,
        provider=provider,
    )

    matched: List[Dict[str, Any]] = []
    for cp in checkpoints:
        bkey = _coord_bucket(cp["latitude"], cp["longitude"])
        if bkey in errors_by_bucket:
            matched.append(
                {
                    "forecast_available": False,
                    "forecast_source": provider,
                    "is_demo": provider == "demo",
                    "forecast_note": errors_by_bucket[bkey],
                    "wind_speed": None,
                    "rain_intensity": None,
                    "snow_intensity": None,
                    "temperature_f": None,
                    "weather_condition": "Unavailable",
                }
            )
        else:
            matched.append(match_forecast_at_time(series_by_bucket[bkey], cp["estimated_arrival_time"]))

    return matched, provider, (provider == "demo")


def build_corridor_forecast_grid(
    corridor_points: List[Dict[str, Any]],
    departure_datetime: datetime,
    load_weight: int,
    route_index: int = 1,
    use_demo: bool = False,
    offset_hours: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Build corridor weather + risk grid across 0-48h forecast offsets relative to departure_datetime.
    Uses actual hourly forecast data cached per spatial bucket and evaluates load-specific rules.
    """
    from services.risk_engine import evaluate_checkpoint_risk

    provider = _active_provider(use_demo=use_demo)

    # Cap sampled corridor points for smooth heatmap rendering while preserving endpoints
    if len(corridor_points) > 24:
        step = (len(corridor_points) - 1) / 23.0
        sampled = [corridor_points[round(i * step)] for i in range(23)]
        sampled.append(corridor_points[-1])
    else:
        sampled = list(corridor_points)

    unique_buckets: Dict[Tuple[float, float], Tuple[float, float]] = {}
    for pt in sampled:
        bucket = _coord_bucket(float(pt["latitude"]), float(pt["longitude"]))
        if bucket not in unique_buckets:
            unique_buckets[bucket] = (float(pt["latitude"]), float(pt["longitude"]))

    series_by_bucket, errors_by_bucket = _fetch_series_for_buckets(
        unique_buckets=unique_buckets,
        base_time=departure_datetime,
        route_index=route_index,
        provider=provider,
    )

    offsets = [offset_hours] if offset_hours is not None else list(range(0, 49))
    frames: List[Dict[str, Any]] = []

    for h in offsets:
        target_dt = departure_datetime + timedelta(hours=h)
        points_at_hour: List[Dict[str, Any]] = []
        winds: List[float] = []
        rains: List[float] = []
        snows: List[float] = []
        highest_level = "LOW"
        highest_score = 0.0
        available_count = 0

        for idx, pt in enumerate(sampled, start=1):
            lat = float(pt["latitude"])
            lng = float(pt["longitude"])
            bkey = _coord_bucket(lat, lng)
            if bkey in errors_by_bucket:
                fc = {
                    "forecast_available": False,
                    "forecast_note": errors_by_bucket[bkey],
                    "wind_speed": None,
                    "rain_intensity": None,
                    "snow_intensity": None,
                    "temperature_f": None,
                    "weather_condition": "Unavailable",
                }
            else:
                fc = match_forecast_at_time(series_by_bucket[bkey], target_dt)

            assessment = evaluate_checkpoint_risk(
                wind_speed=fc["wind_speed"],
                rain_intensity=fc["rain_intensity"],
                snow_intensity=fc["snow_intensity"],
                load_weight=load_weight,
                forecast_available=fc["forecast_available"],
                forecast_note=fc["forecast_note"],
            )

            if fc["forecast_available"]:
                available_count += 1
                winds.append(float(fc["wind_speed"]))
                rains.append(float(fc["rain_intensity"]))
                snows.append(float(fc["snow_intensity"]))
                if assessment.risk_score > highest_score:
                    highest_score = assessment.risk_score
                    highest_level = assessment.risk_level

            points_at_hour.append(
                {
                    "index": idx,
                    "latitude": lat,
                    "longitude": lng,
                    "distance_from_origin": round(float(pt.get("distance_from_origin", 0.0)), 2),
                    "wind_speed": fc["wind_speed"],
                    "rain_intensity": fc["rain_intensity"],
                    "snow_intensity": fc["snow_intensity"],
                    "temperature_f": fc["temperature_f"],
                    "weather_condition": fc["weather_condition"],
                    "forecast_available": fc["forecast_available"],
                    "forecast_note": fc["forecast_note"],
                    "risk_level": assessment.risk_level,
                    "risk_score": assessment.risk_score,
                    "risk_explanation": assessment.explanation,
                }
            )

        if available_count == 0:
            overall_risk = "UNAVAILABLE"
        else:
            overall_risk = highest_level

        frames.append(
            {
                "offset_hours": h,
                "forecast_time": target_dt.isoformat(),
                "forecast_available": available_count > 0,
                "available_points": available_count,
                "total_points": len(sampled),
                "overall_risk": overall_risk,
                "max_wind_speed": round(max(winds), 1) if winds else None,
                "avg_wind_speed": round(sum(winds) / len(winds), 1) if winds else None,
                "max_rain_intensity": round(max(rains), 3) if rains else None,
                "max_snow_intensity": round(max(snows), 3) if snows else None,
                "points": points_at_hour,
            }
        )

    return {
        "weather_provider": provider,
        "is_demo": provider == "demo",
        "frames": frames,
    }
