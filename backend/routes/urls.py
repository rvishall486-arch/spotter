from django.urls import path

from .views import (
    AnalyzeRouteView,
    GeocodeAutocompleteView,
    HealthCheckView,
    RouteWeatherCorridorView,
)

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="api-health"),
    path("geocode/", GeocodeAutocompleteView.as_view(), name="api-geocode"),
    path("routes/analyze/", AnalyzeRouteView.as_view(), name="api-routes-analyze"),
    path("routes/weather/", RouteWeatherCorridorView.as_view(), name="api-routes-weather"),
]
