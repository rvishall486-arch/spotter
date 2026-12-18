from rest_framework import serializers

from .models import RouteOption, RouteSearch, WeatherCheckpoint


class AnalyzeRouteInputSerializer(serializers.Serializer):
    origin = serializers.CharField(max_length=255, allow_blank=False, trim_whitespace=True)
    origin_lat = serializers.FloatField(required=False, allow_null=True, min_value=-90.0, max_value=90.0)
    origin_lng = serializers.FloatField(required=False, allow_null=True, min_value=-180.0, max_value=180.0)
    destination = serializers.CharField(max_length=255, allow_blank=False, trim_whitespace=True)
    destination_lat = serializers.FloatField(required=False, allow_null=True, min_value=-90.0, max_value=90.0)
    destination_lng = serializers.FloatField(required=False, allow_null=True, min_value=-180.0, max_value=180.0)
    departure_datetime = serializers.DateTimeField()
    load_weight = serializers.IntegerField(min_value=1000, max_value=200000)
    checkpoint_interval = serializers.ChoiceField(choices=[10, 25, 50], default=25)
    demo_mode = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if attrs["origin"].lower() == attrs["destination"].lower():
            raise serializers.ValidationError("Origin and destination must be different locations.")
        return attrs


class CorridorPointInputSerializer(serializers.Serializer):
    latitude = serializers.FloatField(min_value=-90.0, max_value=90.0)
    longitude = serializers.FloatField(min_value=-180.0, max_value=180.0)
    distance_from_origin = serializers.FloatField(required=False, default=0.0, min_value=0.0)


class WeatherCorridorInputSerializer(serializers.Serializer):
    route_option_id = serializers.IntegerField(required=False, allow_null=True)
    checkpoints = CorridorPointInputSerializer(many=True, required=False)
    departure_datetime = serializers.DateTimeField(required=False, allow_null=True)
    load_weight = serializers.IntegerField(required=False, allow_null=True, min_value=1000, max_value=200000)
    offset_hours = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=48)
    route_index = serializers.IntegerField(required=False, default=1, min_value=1, max_value=3)
    demo_mode = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if not attrs.get("route_option_id"):
            if not attrs.get("checkpoints") or not attrs.get("departure_datetime") or not attrs.get("load_weight"):
                raise serializers.ValidationError(
                    "Provide either 'route_option_id' or ('checkpoints', 'departure_datetime', and 'load_weight')."
                )
        return attrs


class WeatherCheckpointSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeatherCheckpoint
        fields = [
            "id",
            "checkpoint_number",
            "location_name",
            "latitude",
            "longitude",
            "distance_from_origin",
            "segment_miles",
            "estimated_arrival_time",
            "wind_speed",
            "rain_intensity",
            "snow_intensity",
            "temperature_f",
            "weather_condition",
            "forecast_available",
            "forecast_source",
            "forecast_note",
            "risk_level",
            "risk_score",
            "risk_explanation",
        ]


class RouteOptionSerializer(serializers.ModelSerializer):
    checkpoints = WeatherCheckpointSerializer(many=True, read_only=True)
    checkpoint_count = serializers.SerializerMethodField()

    class Meta:
        model = RouteOption
        fields = [
            "id",
            "route_index",
            "route_name",
            "distance",
            "duration",
            "eta",
            "geometry",
            "overall_risk",
            "average_risk_score",
            "low_risk_miles",
            "moderate_risk_miles",
            "high_risk_miles",
            "severe_risk_miles",
            "no_travel_miles",
            "unavailable_miles",
            "no_travel_checkpoints",
            "unavailable_checkpoints",
            "recommendation_status",
            "recommendation_reason",
            "is_recommended",
            "checkpoint_count",
            "checkpoints",
        ]

    def get_checkpoint_count(self, obj: RouteOption) -> int:
        return obj.checkpoints.count()


class RouteOptionBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = RouteOption
        fields = [
            "id",
            "route_index",
            "route_name",
            "distance",
            "duration",
            "eta",
            "overall_risk",
            "average_risk_score",
            "severe_risk_miles",
            "high_risk_miles",
            "no_travel_checkpoints",
            "recommendation_status",
            "is_recommended",
        ]


class RouteSearchSummarySerializer(serializers.ModelSerializer):
    recommended_route = serializers.SerializerMethodField()
    route_options = RouteOptionBriefSerializer(many=True, read_only=True)

    class Meta:
        model = RouteSearch
        fields = [
            "id",
            "origin",
            "destination",
            "departure_datetime",
            "load_weight",
            "checkpoint_interval",
            "routing_provider",
            "weather_provider",
            "is_demo",
            "no_safe_route",
            "recommendation_summary",
            "recommendation_warning",
            "created_at",
            "recommended_route",
            "route_options",
        ]

    def get_recommended_route(self, obj: RouteSearch):
        rec = obj.route_options.filter(is_recommended=True).first()
        if rec:
            return RouteOptionBriefSerializer(rec).data
        return None


class RouteSearchDetailSerializer(serializers.ModelSerializer):
    route_options = RouteOptionSerializer(many=True, read_only=True)

    class Meta:
        model = RouteSearch
        fields = [
            "id",
            "origin",
            "origin_lat",
            "origin_lng",
            "destination",
            "destination_lat",
            "destination_lng",
            "departure_datetime",
            "load_weight",
            "checkpoint_interval",
            "routing_provider",
            "weather_provider",
            "is_demo",
            "no_safe_route",
            "recommendation_summary",
            "recommendation_warning",
            "created_at",
            "route_options",
        ]
