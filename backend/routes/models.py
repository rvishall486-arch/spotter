from django.db import models


class RouteSearch(models.Model):
    """Represents a user-submitted truck route weather analysis query."""

    INTERVAL_CHOICES = (
        (10, "10 miles"),
        (25, "25 miles"),
        (50, "50 miles"),
    )

    origin = models.CharField(max_length=255)
    origin_lat = models.FloatField()
    origin_lng = models.FloatField()
    destination = models.CharField(max_length=255)
    destination_lat = models.FloatField()
    destination_lng = models.FloatField()
    departure_datetime = models.DateTimeField()
    load_weight = models.PositiveIntegerField(help_text="Truck load weight in pounds (lb)")
    checkpoint_interval = models.PositiveIntegerField(choices=INTERVAL_CHOICES, default=25)
    routing_provider = models.CharField(max_length=64, default="osrm")
    weather_provider = models.CharField(max_length=64, default="open_meteo")
    is_demo = models.BooleanField(default=False)
    no_safe_route = models.BooleanField(default=False)
    recommendation_summary = models.TextField(blank=True)
    recommendation_warning = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.origin} -> {self.destination} ({self.load_weight} lb)"


class RouteOption(models.Model):
    """Represents one of the 3 alternative routes generated for a RouteSearch."""

    RISK_LEVEL_CHOICES = (
        ("LOW", "Low"),
        ("MODERATE", "Moderate"),
        ("HIGH", "High"),
        ("SEVERE", "Severe"),
        ("NO_TRAVEL", "No Travel"),
        ("UNAVAILABLE", "Forecast Unavailable"),
    )

    RECOMMENDATION_STATUS_CHOICES = (
        ("RECOMMENDED", "Recommended"),
        ("ALTERNATIVE", "Alternative"),
        ("UNSAFE", "Unsafe - No Travel"),
    )

    route_search = models.ForeignKey(
        RouteSearch,
        related_name="route_options",
        on_delete=models.CASCADE,
    )
    route_index = models.PositiveSmallIntegerField(default=1)
    route_name = models.CharField(max_length=120)
    distance = models.FloatField(help_text="Total route distance in miles")
    duration = models.FloatField(help_text="Estimated travel time in minutes")
    eta = models.DateTimeField()
    geometry = models.JSONField(default=list, help_text="Polyline coordinates as [[lat, lng], ...]")
    overall_risk = models.CharField(max_length=20, choices=RISK_LEVEL_CHOICES, default="LOW")
    average_risk_score = models.FloatField(default=1.0)
    low_risk_miles = models.FloatField(default=0.0)
    moderate_risk_miles = models.FloatField(default=0.0)
    high_risk_miles = models.FloatField(default=0.0)
    severe_risk_miles = models.FloatField(default=0.0)
    no_travel_miles = models.FloatField(default=0.0)
    unavailable_miles = models.FloatField(default=0.0)
    no_travel_checkpoints = models.PositiveIntegerField(default=0)
    unavailable_checkpoints = models.PositiveIntegerField(default=0)
    recommendation_status = models.CharField(
        max_length=30,
        choices=RECOMMENDATION_STATUS_CHOICES,
        default="ALTERNATIVE",
    )
    recommendation_reason = models.TextField(blank=True)
    is_recommended = models.BooleanField(default=False)

    class Meta:
        ordering = ["route_index"]

    def __str__(self) -> str:
        return f"{self.route_name} ({self.distance:.1f} mi, {self.overall_risk})"


class WeatherCheckpoint(models.Model):
    """Represents a sampled weather checkpoint along a RouteOption."""

    RISK_LEVEL_CHOICES = RouteOption.RISK_LEVEL_CHOICES

    route_option = models.ForeignKey(
        RouteOption,
        related_name="checkpoints",
        on_delete=models.CASCADE,
    )
    checkpoint_number = models.PositiveIntegerField()
    location_name = models.CharField(max_length=255, blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    distance_from_origin = models.FloatField(help_text="Cumulative distance from origin in miles")
    segment_miles = models.FloatField(default=0.0)
    estimated_arrival_time = models.DateTimeField()
    wind_speed = models.FloatField(null=True, blank=True, help_text="Wind speed in mph")
    rain_intensity = models.FloatField(null=True, blank=True, help_text="Rainfall intensity in in/hr")
    snow_intensity = models.FloatField(null=True, blank=True, help_text="Snowfall intensity in in/hr")
    temperature_f = models.FloatField(null=True, blank=True, help_text="Temperature in Fahrenheit")
    weather_condition = models.CharField(max_length=100, blank=True)
    forecast_available = models.BooleanField(default=True)
    forecast_source = models.CharField(max_length=64, blank=True)
    forecast_note = models.CharField(max_length=255, blank=True)
    risk_level = models.CharField(max_length=20, choices=RISK_LEVEL_CHOICES, default="LOW")
    risk_score = models.FloatField(default=1.0)
    risk_explanation = models.TextField()

    class Meta:
        ordering = ["checkpoint_number"]

    def __str__(self) -> str:
        return f"CP#{self.checkpoint_number} ({self.distance_from_origin:.1f} mi) - {self.risk_level}"
