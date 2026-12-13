from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.serializers import PlaceSerializer
from apps.core.services import PlaceService


class PlaceListCreateAPIView(APIView):
    """API REST — délègue au service (repository pattern)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.service = PlaceService()

    def get(self, request):
        places = self.service.list_places(active_only=True)
        return Response(PlaceSerializer(places, many=True).data)

    def post(self, request):
        serializer = PlaceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        place = self.service.create_place(**serializer.validated_data)
        return Response(PlaceSerializer(place).data, status=status.HTTP_201_CREATED)


class PlaceDetailAPIView(APIView):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.service = PlaceService()

    def get(self, request, pk: int):
        place = self.service.get_place(pk)
        if place is None:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(PlaceSerializer(place).data)
