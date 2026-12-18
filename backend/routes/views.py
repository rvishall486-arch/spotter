from datetime import timedelta

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from services.checkpoint_service import (
    compute_cumulative_distances,
    generate_checkpoints,
    interpolate_point_at_fraction,
)
from services.geocoding_service import GeocodingError, autocomplete_locations, geocode_location
from services.recommendation_service import recommend_routes, summarize_route_risk
from services.risk_engine import evaluate_checkpoint_risk
from services.routing_service import RoutingError, generate_three_routes
from services.weather_service import (
    WeatherServiceError,
    build_corridor_forecast_grid,
    fetch_forecasts_for_checkpoints,
)

from .serializers import (
    AnalyzeRouteInputSerializer,
    WeatherCorridorInputSerializer,
)


class HealthCheckView(APIView):
    """GET /api/health/ - Backend and provider configuration health check."""

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        routing_mode = "demo" if settings.DEMO_MODE else (
            "openrouteservice" if settings.ORS_API_KEY else "osrm"
        )
        weather_mode = "demo" if settings.DEMO_MODE else (
            "openweathermap" if settings.OPENWEATHER_API_KEY else "open_meteo"
        )
        return Response(
            {
                "status": "ok",
                "routing_provider": routing_mode,
                "weather_provider": weather_mode,
                "demo_mode_forced": settings.DEMO_MODE,
                "ors_configured": bool(settings.ORS_API_KEY),
                "openweather_configured": bool(settings.OPENWEATHER_API_KEY),
            },
            status=status.HTTP_200_OK,
        )


class GeocodeAutocompleteView(APIView):
    """GET /api/geocode/?q=... - Location autocomplete candidates."""

    def get(self, request):
        query = request.query_params.get("q", "").strip()
        use_demo = request.query_params.get("demo_mode", "false").lower() in ("1", "true", "yes")
        if len(query) < 2 and not use_demo:
            return Response({"results": [], "is_demo": use_demo, "provider": "nominatim"})
        try:
            payload = autocomplete_locations(query=query, use_demo=use_demo)
            return Response(payload, status=status.HTTP_200_OK)
        except GeocodingError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class AnalyzeRouteView(APIView):
    """
    POST /api/routes/analyze/
    Geocode origin/destination, generate 3 routes, sample checkpoints,
    fetch ETA-aligned weather forecasts, evaluate load-specific risk rules,
    and return a request-scoped recommendation without persisting results.
    """

    def post(self, request):
        serializer = AnalyzeRouteInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid route analysis input.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        use_demo = bool(data.get("demo_mode", False) or settings.DEMO_MODE)

        try:
            origin_geo = geocode_location(
                data["origin"],
                lat=data.get("origin_lat"),
                lng=data.get("origin_lng"),
                use_demo=use_demo,
            )
            dest_geo = geocode_location(
                data["destination"],
                lat=data.get("destination_lat"),
                lng=data.get("destination_lng"),
                use_demo=use_demo,
            )
        except GeocodingError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            routing_result = generate_three_routes(
                origin_geo["lat"],
                origin_geo["lng"],
                dest_geo["lat"],
                dest_geo["lng"],
                use_demo=use_demo,
            )
        except RoutingError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        departure_dt = data["departure_datetime"]
        load_weight = data["load_weight"]
        interval = int(data["checkpoint_interval"])

        evaluated_routes = []
        weather_provider_used = "open_meteo"
        weather_is_demo = use_demo

        for route in routing_result["routes"]:
            sampled = generate_checkpoints(
                geometry=route["geometry"],
                total_distance_miles=route["distance"],
                total_duration_minutes=route["duration"],
                departure_datetime=departure_dt,
                interval_miles=interval,
            )

            cp_inputs = [
                {
                    "checkpoint_number": cp.checkpoint_number,
                    "latitude": cp.latitude,
                    "longitude": cp.longitude,
                    "distance_from_origin": cp.distance_from_origin,
                    "segment_miles": cp.segment_miles,
                    "estimated_arrival_time": cp.estimated_arrival_time,
                }
                for cp in sampled
            ]

            try:
                forecasts, wx_provider, wx_demo = fetch_forecasts_for_checkpoints(
                    cp_inputs,
                    base_time=departure_dt,
                    route_index=route["route_index"],
                    use_demo=use_demo,
                )
            except WeatherServiceError as exc:
                return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

            weather_provider_used = wx_provider
            weather_is_demo = weather_is_demo or wx_demo

            checkpoint_dicts = []
            for cp_info, fc in zip(cp_inputs, forecasts):
                assessment = evaluate_checkpoint_risk(
                    wind_speed=fc["wind_speed"],
                    rain_intensity=fc["rain_intensity"],
                    snow_intensity=fc["snow_intensity"],
                    load_weight=load_weight,
                    forecast_available=fc["forecast_available"],
                    forecast_note=fc["forecast_note"],
                )
                location_label = (
                    f"{origin_geo['name']} (Origin)"
                    if cp_info["checkpoint_number"] == 1
                    else (
                        f"{dest_geo['name']} (Destination)"
                        if cp_info["checkpoint_number"] == len(cp_inputs)
                        else f"Mile {cp_info['distance_from_origin']:.0f} Checkpoint"
                    )
                )
                checkpoint_dicts.append(
                    {
                        **cp_info,
                        "location_name": location_label,
                        "wind_speed": fc["wind_speed"],
                        "rain_intensity": fc["rain_intensity"],
                        "snow_intensity": fc["snow_intensity"],
                        "temperature_f": fc["temperature_f"],
                        "weather_condition": fc["weather_condition"],
                        "forecast_available": fc["forecast_available"],
                        "forecast_source": fc["forecast_source"],
                        "forecast_note": fc["forecast_note"],
                        "risk_level": assessment.risk_level,
                        "risk_score": assessment.risk_score,
                        "risk_explanation": assessment.explanation,
                    }
                )

            summary = summarize_route_risk(checkpoint_dicts, route["distance"])
            eta = departure_dt + timedelta(minutes=route["duration"])
            evaluated_routes.append(
                {
                    **route,
                    **summary,
                    "eta": eta,
                    "checkpoints": checkpoint_dicts,
                }
            )

        rec_result = recommend_routes(evaluated_routes)

        route_options = []
        for route in rec_result["routes"]:
            checkpoints = [
                {"id": cp["checkpoint_number"], **cp}
                for cp in route["checkpoints"]
            ]
            route_options.append(
                {
                    "id": route["route_index"],
                    **route,
                    "checkpoint_count": len(checkpoints),
                    "checkpoints": checkpoints,
                }
            )

        return Response(
            {
                "origin": origin_geo["name"],
                "origin_lat": origin_geo["lat"],
                "origin_lng": origin_geo["lng"],
                "destination": dest_geo["name"],
                "destination_lat": dest_geo["lat"],
                "destination_lng": dest_geo["lng"],
                "departure_datetime": departure_dt,
                "load_weight": load_weight,
                "checkpoint_interval": interval,
                "routing_provider": routing_result["provider"],
                "weather_provider": weather_provider_used,
                "is_demo": bool(routing_result["is_demo"] or weather_is_demo),
                "no_safe_route": rec_result["no_safe_route"],
                "recommendation_summary": rec_result["recommendation_summary"],
                "recommendation_warning": rec_result["recommendation_warning"],
                "route_options": route_options,
            },
            status=status.HTTP_200_OK,
        )


class RouteWeatherCorridorView(APIView):
    """
    POST /api/routes/weather/
    Retrieve checkpoint-level / corridor-level weather forecasts across 0-48h offsets
    for the interactive weather heatmap slider.
    """

    def post(self, request):
        serializer = WeatherCorridorInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid weather corridor request.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        geometry = data.get("route_geometry")
        if geometry:
            if len(geometry) >= 2:
                cum_dists = compute_cumulative_distances(geometry)
                total_dist = float(data.get("route_distance") or cum_dists[-1] or 0.0)
                sample_count = 24
                checkpoints = []
                for idx in range(sample_count):
                    fraction = idx / (sample_count - 1)
                    lat, lng = interpolate_point_at_fraction(geometry, cum_dists, fraction)
                    checkpoints.append(
                        {
                            "latitude": lat,
                            "longitude": lng,
                            "distance_from_origin": round(total_dist * fraction, 2),
                        }
                    )
            departure_dt = data["departure_datetime"]
            load_weight = data["load_weight"]
            route_index = data.get("route_index", 1)
            use_demo = bool(data.get("demo_mode") or settings.DEMO_MODE)
        else:
            checkpoints = data["checkpoints"]
            departure_dt = data["departure_datetime"]
            load_weight = data["load_weight"]
            route_index = data.get("route_index", 1)
            use_demo = bool(data.get("demo_mode") or settings.DEMO_MODE)

        try:
            grid = build_corridor_forecast_grid(
                corridor_points=checkpoints,
                departure_datetime=departure_dt,
                load_weight=load_weight,
                route_index=route_index,
                use_demo=use_demo,
                offset_hours=data.get("offset_hours"),
            )
        except WeatherServiceError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(
            {
                "route_index": route_index,
                "departure_datetime": departure_dt.isoformat(),
                "load_weight": load_weight,
                **grid,
            },
            status=status.HTTP_200_OK,
        )
