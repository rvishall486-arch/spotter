from django.contrib import admin

from .models import RouteOption, RouteSearch, WeatherCheckpoint


@admin.register(RouteSearch)
class RouteSearchAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "origin",
        "destination",
        "departure_datetime",
        "load_weight",
        "checkpoint_interval",
        "is_demo",
        "no_safe_route",
        "created_at",
    )
    list_filter = ("is_demo", "no_safe_route", "checkpoint_interval")
    search_fields = ("origin", "destination")


@admin.register(RouteOption)
class RouteOptionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "route_search",
        "route_name",
        "distance",
        "duration",
        "overall_risk",
        "recommendation_status",
        "is_recommended",
    )
    list_filter = ("overall_risk", "recommendation_status", "is_recommended")


@admin.register(WeatherCheckpoint)
class WeatherCheckpointAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "route_option",
        "checkpoint_number",
        "distance_from_origin",
        "wind_speed",
        "rain_intensity",
        "snow_intensity",
        "risk_level",
        "forecast_available",
    )
    list_filter = ("risk_level", "forecast_available")
