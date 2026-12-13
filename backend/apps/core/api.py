from uuid import UUID

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.serializers import PlaceSerializer, places_to_geojson
from apps.core.services import PlaceService


class PlaceGeoJSONAPIView(APIView):
    """Lieux publiés au format GeoJSON, pour la carte du site et de l'appli."""

    def get(self, request):
        return Response(places_to_geojson(PlaceService().list_for_map()))


class PlaceListCreateAPIView(APIView):
    """API REST des lieux, délègue au service (repository pattern)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.service = PlaceService()

    def get(self, request):
        places = self.service.list_places(published_only=True)
        return Response(PlaceSerializer(places, many=True).data)

    def post(self, request):
        serializer = PlaceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        created_by = request.user if request.user.is_authenticated else None
        place = self.service.create_place(created_by=created_by, **serializer.validated_data)
        return Response(PlaceSerializer(place).data, status=status.HTTP_201_CREATED)


class PlaceDetailAPIView(APIView):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.service = PlaceService()

    def get(self, request, pk: UUID):
        place = self.service.get_place(pk)
        if place is None:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(PlaceSerializer(place).data)
