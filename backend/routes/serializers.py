from rest_framework import serializers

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
    route_geometry = serializers.ListField(
        child=serializers.ListField(child=serializers.FloatField()),
        required=False,
    )
    route_distance = serializers.FloatField(required=False, min_value=0.0)
    checkpoints = CorridorPointInputSerializer(many=True, required=False)
    departure_datetime = serializers.DateTimeField(required=False, allow_null=True)
    load_weight = serializers.IntegerField(required=False, allow_null=True, min_value=1000, max_value=200000)
    offset_hours = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=48)
    route_index = serializers.IntegerField(required=False, default=1, min_value=1, max_value=3)
    demo_mode = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        geometry = attrs.get("route_geometry")
        if geometry and len(geometry) < 2:
            raise serializers.ValidationError({"route_geometry": "At least two coordinates are required."})
        if not geometry and not attrs.get("checkpoints"):
            raise serializers.ValidationError("Provide route_geometry or checkpoints.")
        if not attrs.get("departure_datetime") or not attrs.get("load_weight"):
            raise serializers.ValidationError("Provide departure_datetime and load_weight.")
        return attrs
