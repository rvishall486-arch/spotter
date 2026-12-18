from django.urls import path

from .views import (
    AnalyzeRouteView,
    DashboardStatsView,
    GeocodeAutocompleteView,
    HealthCheckView,
    RouteHistoryListView,
    RouteSearchDetailView,
    RouteWeatherCorridorView,
)

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="api-health"),
    path("geocode/", GeocodeAutocompleteView.as_view(), name="api-geocode"),
    path("routes/analyze/", AnalyzeRouteView.as_view(), name="api-routes-analyze"),
    path("routes/weather/", RouteWeatherCorridorView.as_view(), name="api-routes-weather"),
    path("routes/history/", RouteHistoryListView.as_view(), name="api-routes-history"),
    path("routes/stats/", DashboardStatsView.as_view(), name="api-routes-stats"),
    path("routes/<int:pk>/", RouteSearchDetailView.as_view(), name="api-routes-detail"),
]
