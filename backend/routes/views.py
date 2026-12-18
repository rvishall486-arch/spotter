from datetime import timedelta

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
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

from .models import RouteOption, RouteSearch, WeatherCheckpoint
from .serializers import (
    AnalyzeRouteInputSerializer,
    RouteSearchDetailSerializer,
    RouteSearchSummarySerializer,
    WeatherCorridorInputSerializer,
)


class HealthCheckView(APIView):
    """GET /api/health/ - Backend, database, and provider configuration health check."""

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        db_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception:
            db_ok = False

        routing_mode = "demo" if settings.DEMO_MODE else (
            "openrouteservice" if settings.ORS_API_KEY else "osrm"
        )
        weather_mode = "demo" if settings.DEMO_MODE else (
            "openweathermap" if settings.OPENWEATHER_API_KEY else "open_meteo"
        )
        return Response(
            {
                "status": "ok" if db_ok else "degraded",
                "database": "connected" if db_ok else "error",
                "routing_provider": routing_mode,
                "weather_provider": weather_mode,
                "demo_mode_forced": settings.DEMO_MODE,
                "ors_configured": bool(settings.ORS_API_KEY),
                "openweather_configured": bool(settings.OPENWEATHER_API_KEY),
            },
            status=status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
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
    recommend the safest route, and persist results.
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

        with transaction.atomic():
            search_obj = RouteSearch.objects.create(
                origin=origin_geo["name"],
                origin_lat=origin_geo["lat"],
                origin_lng=origin_geo["lng"],
                destination=dest_geo["name"],
                destination_lat=dest_geo["lat"],
                destination_lng=dest_geo["lng"],
                departure_datetime=departure_dt,
                load_weight=load_weight,
                checkpoint_interval=interval,
                routing_provider=routing_result["provider"],
                weather_provider=weather_provider_used,
                is_demo=bool(routing_result["is_demo"] or weather_is_demo),
                no_safe_route=rec_result["no_safe_route"],
                recommendation_summary=rec_result["recommendation_summary"],
                recommendation_warning=rec_result["recommendation_warning"],
            )

            for r in rec_result["routes"]:
                option_obj = RouteOption.objects.create(
                    route_search=search_obj,
                    route_index=r["route_index"],
                    route_name=r["route_name"],
                    distance=r["distance"],
                    duration=r["duration"],
                    eta=r["eta"],
                    geometry=r["geometry"],
                    overall_risk=r["overall_risk"],
                    average_risk_score=r["average_risk_score"],
                    low_risk_miles=r["low_risk_miles"],
                    moderate_risk_miles=r["moderate_risk_miles"],
                    high_risk_miles=r["high_risk_miles"],
                    severe_risk_miles=r["severe_risk_miles"],
                    no_travel_miles=r["no_travel_miles"],
                    unavailable_miles=r["unavailable_miles"],
                    no_travel_checkpoints=r["no_travel_checkpoints"],
                    unavailable_checkpoints=r["unavailable_checkpoints"],
                    recommendation_status=r["recommendation_status"],
                    recommendation_reason=r["recommendation_reason"],
                    is_recommended=r["is_recommended"],
                )
                WeatherCheckpoint.objects.bulk_create(
                    [
                        WeatherCheckpoint(
                            route_option=option_obj,
                            checkpoint_number=cp["checkpoint_number"],
                            location_name=cp["location_name"],
                            latitude=cp["latitude"],
                            longitude=cp["longitude"],
                            distance_from_origin=cp["distance_from_origin"],
                            segment_miles=cp["segment_miles"],
                            estimated_arrival_time=cp["estimated_arrival_time"],
                            wind_speed=cp["wind_speed"],
                            rain_intensity=cp["rain_intensity"],
                            snow_intensity=cp["snow_intensity"],
                            temperature_f=cp["temperature_f"],
                            weather_condition=cp["weather_condition"],
                            forecast_available=cp["forecast_available"],
                            forecast_source=cp["forecast_source"],
                            forecast_note=cp["forecast_note"],
                            risk_level=cp["risk_level"],
                            risk_score=cp["risk_score"],
                            risk_explanation=cp["risk_explanation"],
                        )
                        for cp in r["checkpoints"]
                    ]
                )

        detail = RouteSearchDetailSerializer(search_obj).data
        return Response(detail, status=status.HTTP_201_CREATED)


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
        route_option_id = data.get("route_option_id")

        if route_option_id:
            option = get_object_or_404(
                RouteOption.objects.select_related("route_search").prefetch_related("checkpoints"),
                pk=route_option_id,
            )
            geometry = option.geometry or []
            if len(geometry) >= 2:
                cum_dists = compute_cumulative_distances(geometry)
                total_dist = float(option.distance or cum_dists[-1] or 0.0)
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
            else:
                checkpoints = [
                    {
                        "latitude": cp.latitude,
                        "longitude": cp.longitude,
                        "distance_from_origin": cp.distance_from_origin,
                    }
                    for cp in option.checkpoints.all()
                ]
            departure_dt = data.get("departure_datetime") or option.route_search.departure_datetime
            load_weight = data.get("load_weight") or option.route_search.load_weight
            route_index = option.route_index
            use_demo = bool(data.get("demo_mode") or option.route_search.is_demo or settings.DEMO_MODE)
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
                "route_option_id": route_option_id,
                "departure_datetime": departure_dt.isoformat(),
                "load_weight": load_weight,
                **grid,
            },
            status=status.HTTP_200_OK,
        )


class RouteHistoryListView(generics.ListAPIView):
    """GET /api/routes/history/ - Paginated list of previous route searches."""

    serializer_class = RouteSearchSummarySerializer
    queryset = RouteSearch.objects.prefetch_related("route_options").all()


class RouteSearchDetailView(generics.RetrieveDestroyAPIView):
    """GET / DELETE /api/routes/<id>/ - Retrieve or remove a full route analysis."""

    serializer_class = RouteSearchDetailSerializer
    queryset = RouteSearch.objects.prefetch_related("route_options__checkpoints").all()


class DashboardStatsView(APIView):
    """GET /api/routes/stats/ - Aggregated fleet weather routing analytics for Dashboard."""

    def get(self, request):
        total_searches = RouteSearch.objects.count()
        recommended_routes = RouteOption.objects.filter(is_recommended=True).count()
        severe_routes = RouteOption.objects.filter(overall_risk="SEVERE").count()
        no_travel_alerts = RouteOption.objects.filter(no_travel_checkpoints__gt=0).count()

        avg_duration = (
            RouteOption.objects.filter(is_recommended=True).aggregate(avg=Avg("duration"))["avg"]
            or RouteOption.objects.aggregate(avg=Avg("duration"))["avg"]
            or 0.0
        )

        risk_counts_raw = (
            WeatherCheckpoint.objects.values("risk_level")
            .annotate(count=Count("id"))
        )
        risk_distribution = {
            "LOW": 0,
            "MODERATE": 0,
            "HIGH": 0,
            "SEVERE": 0,
            "NO_TRAVEL": 0,
            "UNAVAILABLE": 0,
        }
        for row in risk_counts_raw:
            lvl = row["risk_level"]
            if lvl in risk_distribution:
                risk_distribution[lvl] = row["count"]

        wx_agg = WeatherCheckpoint.objects.filter(forecast_available=True).aggregate(
            avg_wind=Avg("wind_speed"),
            avg_rain=Avg("rain_intensity"),
            avg_snow=Avg("snow_intensity"),
        )
        top_conditions = list(
            WeatherCheckpoint.objects.filter(forecast_available=True)
            .exclude(weather_condition="")
            .values("weather_condition")
            .annotate(count=Count("id"))
            .order_by("-count")[:5]
        )

        recent = RouteSearch.objects.prefetch_related("route_options").all()[:6]
        recent_data = RouteSearchSummarySerializer(recent, many=True).data

        return Response(
            {
                "total_routes_analyzed": total_searches,
                "recommended_routes": recommended_routes,
                "routes_with_severe_weather": severe_routes,
                "no_travel_alerts": no_travel_alerts,
                "average_trip_duration_minutes": round(float(avg_duration), 1),
                "risk_distribution": risk_distribution,
                "weather_condition_summary": {
                    "avg_wind_speed_mph": round(float(wx_agg["avg_wind"] or 0.0), 1),
                    "avg_rain_in_hr": round(float(wx_agg["avg_rain"] or 0.0), 3),
                    "avg_snow_in_hr": round(float(wx_agg["avg_snow"] or 0.0), 3),
                    "top_conditions": top_conditions,
                },
                "recent_searches": recent_data,
            },
            status=status.HTTP_200_OK,
        )
