from rest_framework import serializers

INTERVAL_CHOICES = (10, 25, 50)


class PlanRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(max_length=200)
    destination = serializers.CharField(max_length=200)
    departAt = serializers.DateTimeField()
    loadLbs = serializers.IntegerField(min_value=0, max_value=60_000)
    intervalMiles = serializers.ChoiceField(choices=INTERVAL_CHOICES, default=25)
