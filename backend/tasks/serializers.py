from rest_framework import serializers
from dateutil import parser
from datetime import datetime

class TaskInputSerializer(serializers.Serializer):
    id = serializers.CharField(required=False)  # optional id
    title = serializers.CharField(required=True)
    due_date = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    estimated_hours = serializers.FloatField(required=False, allow_null=True)
    importance = serializers.IntegerField(required=False, allow_null=True)
    dependencies = serializers.ListField(
        child=serializers.CharField(), required=False, allow_empty=True
    )

    def validate_due_date(self, value):
        if value in (None, ""):
            return None
        try:
            dt = parser.isoparse(value)
            return dt
        except Exception:
            raise serializers.ValidationError("due_date must be an ISO-8601 date/time string")

    def validate_importance(self, value):
        if value is None:
            return None
        if not (1 <= value <= 10):
            raise serializers.ValidationError("importance must be integer between 1 and 10")
        return value

    def validate_estimated_hours(self, value):
        if value is None:
            return None
        if value < 0:
            raise serializers.ValidationError("estimated_hours must be non-negative")
        return value

    def to_internal_value(self, data):
        internal = super().to_internal_value(data)
        # convert due_date str -> datetime in validate_due_date
        return internal
