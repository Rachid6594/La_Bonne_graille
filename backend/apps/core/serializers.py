from django.conf import settings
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
            'slug',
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
        read_only_fields = ['id', 'slug', 'status', 'created_at', 'updated_at']


def places_to_geojson(places) -> dict:
    """FeatureCollection pour la carte. Attend un queryset de PlaceRepository.list_for_map()."""
    features = []
    for place in places:
        rating = place.average_rating
        links = list(place.category_links.all())
        primary = next((link.category for link in links if link.is_primary), None)
        features.append({
            'type': 'Feature',
            'geometry': {'type': 'Point', 'coordinates': [float(place.longitude), float(place.latitude)]},
            'properties': {
                'slug': place.slug,
                'name': place.name,
                'url': place.get_absolute_url(),
                'district': place.district,
                'city': place.city,
                'rating': round(rating, 1) if rating is not None else None,
                'review_count': place.review_count,
                'categories': [link.category.slug for link in links],
                'category_name': primary.name if primary else '',
                'sticker': primary.sticker if primary else '',
                'color': primary.color if primary else settings.MAP_DEFAULT_MARKER_COLOR,
            },
        })
    return {'type': 'FeatureCollection', 'features': features}
