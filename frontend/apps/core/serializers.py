from rest_framework import serializers

from apps.core.models import Place


class PlaceSerializer(serializers.ModelSerializer):
    # Calculés par PlaceRepository (annotations), absents juste après une création.
    average_rating = serializers.FloatField(read_only=True, allow_null=True)
    review_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Place
        fields = [
            'id',
            'name',
            'description',
            'latitude',
            'longitude',
            'address',
            'district',
            'city',
            'phone',
            'price_level',
            'opening_hours',
            'status',
            'average_rating',
            'review_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'status', 'created_at', 'updated_at']
