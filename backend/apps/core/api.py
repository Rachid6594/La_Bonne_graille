"""
API publique utilisée par l'appli mobile (et la carte du site).

Lecture ouverte à tous, écriture réservée aux utilisateurs connectés (JWT).
Documentation interactive : /api/docs/.
"""

from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import ImageUploadSerializer
from apps.core.pagination import OptionalPagination
from apps.core.serializers import (
    CategorySerializer,
    CrowdReportSerializer,
    CrowdStatusSerializer,
    HungrySerializer,
    MapAppearanceSerializer,
    MyPlaceSerializer,
    MyReviewSerializer,
    OfferSerializer,
    PhotoSerializer,
    PlaceDetailSerializer,
    PlaceSerializer,
    PlaceWriteSerializer,
    ReportCreateSerializer,
    ReportSerializer,
    ReviewSerializer,
    ReviewWriteSerializer,
    places_to_geojson,
)
from apps.core.services import (
    CategoryService,
    FavoriteService,
    MapSettingsService,
    OfferService,
    PlaceService,
    ReportService,
    ReviewService,
)
from apps.core.throttling import WriteThrottleMixin


def image_or_400(save, uploaded):
    try:
        return save(uploaded)
    except DjangoValidationError as exc:
        raise ValidationError({'image': exc.messages}) from exc


def _float_param(params, name: str) -> float | None:
    value = params.get(name, '').strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError as exc:
        raise ValidationError({name: 'Nombre attendu.'}) from exc


def near_point_from(params) -> tuple[Point | None, int | None]:
    """?lat=12.37&lng=-1.52&radius=2000 : point et rayon en mètres (ou None)."""
    lat, lng = _float_param(params, 'lat'), _float_param(params, 'lng')
    if lat is None and lng is None:
        return None, None
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValidationError({'lat': 'Envoie lat et lng valides ensemble.'})
    radius = _float_param(params, 'radius')
    if radius is not None and radius <= 0:
        raise ValidationError({'radius': 'Rayon en mètres, supérieur à 0.'})
    return Point(lng, lat, srid=4326), int(radius) if radius else None


def bbox_from(params) -> tuple[float, float, float, float] | None:
    """?bbox=lngMin,latMin,lngMax,latMax (zone affichée par la carte)."""
    raw = params.get('bbox', '').strip()
    if not raw:
        return None
    try:
        min_lng, min_lat, max_lng, max_lat = (float(part) for part in raw.split(','))
    except ValueError as exc:
        raise ValidationError({'bbox': 'Format attendu : lngMin,latMin,lngMax,latMax.'}) from exc
    if not (min_lng < max_lng and min_lat < max_lat):
        raise ValidationError({'bbox': 'Les minimums doivent être inférieurs aux maximums.'})
    return min_lng, min_lat, max_lng, max_lat


def published_place_or_404(pk):
    place = PlaceService().get_place(pk)
    if place is None:
        raise NotFound('Lieu introuvable.')
    return place


# Catégories et carte


@extend_schema(tags=['lieux'])
class CategoryListAPIView(generics.ListAPIView):
    """Catégories actives, dans l'ordre d'affichage, avec le nombre de lieux publiés."""

    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        return CategoryService().list_active()


class MapAppearanceAPIView(APIView):
    """Icône de position utilisateur et autres réglages d'apparence carte."""

    permission_classes = [AllowAny]

    @extend_schema(tags=['lieux'], responses={200: MapAppearanceSerializer})
    def get(self, request):
        settings = MapSettingsService().get()
        return Response(MapAppearanceSerializer(settings, context={'request': request}).data)


class PlaceGeoJSONAPIView(APIView):
    """Lieux publiés au format GeoJSON, pour la carte du site et de l'appli."""

    permission_classes = [AllowAny]

    @extend_schema(tags=['lieux'], responses={200: dict}, parameters=[
        OpenApiParameter('bbox', str, description='lngMin,latMin,lngMax,latMax : seulement la zone affichée'),
    ])
    def get(self, request):
        return Response(places_to_geojson(PlaceService().list_for_map(bbox_from(request.query_params))))


# Lieux


@extend_schema_view(
    get=extend_schema(tags=['lieux'], parameters=[
        OpenApiParameter('category', str, description='Slug de catégorie'),
        OpenApiParameter('q', str, description='Recherche dans le nom, le quartier et l\'adresse'),
        OpenApiParameter('city', str),
        OpenApiParameter('lat', float, description='Autour de moi : latitude'),
        OpenApiParameter('lng', float, description='Autour de moi : longitude'),
        OpenApiParameter('radius', int, description='Rayon en mètres (3000 par défaut, 50000 au plus)'),
    ]),
    post=extend_schema(tags=['lieux'], request=PlaceWriteSerializer, responses={201: PlaceDetailSerializer}),
)
class PlaceListCreateAPIView(WriteThrottleMixin, generics.ListCreateAPIView):
    """
    GET : lieux publiés. Sans ?page, liste complète (compatibilité avec l'appli actuelle) ; avec ?page
    (et éventuellement ?page_size, 100 au plus), réponse paginée {count, next, previous, results}.
    Pour la carte, préférer /api/places/geojson/ avec bbox.
    Avec lat et lng : lieux dans le rayon, du plus proche au plus loin, avec distance_m.
    POST : proposer un lieu. Il reste en attente (PENDING) jusqu'à validation par un admin.
    """

    permission_classes = [IsAuthenticatedOrReadOnly]
    serializer_class = PlaceSerializer
    pagination_class = OptionalPagination

    def get_queryset(self):
        params = self.request.query_params
        near, radius_m = near_point_from(params)
        return PlaceService().search_published(
            category=params.get('category', '').strip(),
            query=params.get('q', '').strip(),
            city=params.get('city', '').strip(),
            near=near,
            radius_m=radius_m,
        )

    def create(self, request, *args, **kwargs):
        serializer = PlaceWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = PlaceService()
        place = service.create_place(created_by=request.user, **serializer.validated_data)
        place = service.get_visible(place.pk, request.user)
        return Response(
            PlaceDetailSerializer(place, context={'request': request}).data, status=status.HTTP_201_CREATED,
        )


class PlaceDetailAPIView(WriteThrottleMixin, APIView):
    """
    GET : un lieu publié (son créateur le voit aussi tant qu'il est en attente ou rejeté).
    PATCH, DELETE : le créateur tant que le lieu est en attente, ou un admin.
    """

    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_place(self, pk):
        place = PlaceService().get_visible(pk, self.request.user)
        if place is None:
            raise NotFound('Lieu introuvable.')
        return place

    def get_editable_place(self, pk):
        place = self.get_place(pk)
        if not PlaceService.can_edit(self.request.user, place):
            raise PermissionDenied('Ce lieu ne peut plus être modifié depuis l\'appli.')
        return place

    def detail_response(self, pk):
        place = self.get_place(pk)
        return Response(PlaceDetailSerializer(place, context={'request': self.request}).data)

    @extend_schema(tags=['lieux'], responses={200: PlaceDetailSerializer})
    def get(self, request, pk):
        return self.detail_response(pk)

    @extend_schema(tags=['lieux'], request=PlaceWriteSerializer, responses={200: PlaceDetailSerializer})
    def patch(self, request, pk):
        place = self.get_editable_place(pk)
        serializer = PlaceWriteSerializer(place, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        PlaceService().update_place(place, **serializer.validated_data)
        return self.detail_response(pk)

    @extend_schema(tags=['lieux'], responses={204: None})
    def delete(self, request, pk):
        PlaceService().delete_place(self.get_editable_place(pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PlacePhotoListAPIView(APIView):
    """Ajouter une photo à un lieu (son créateur ou un admin). Envoi en multipart, champ « image »."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_scope = 'uploads'

    @extend_schema(tags=['lieux'], request=ImageUploadSerializer, responses={201: PhotoSerializer})
    def post(self, request, pk):
        service = PlaceService()
        place = service.get_visible(pk, request.user)
        if place is None:
            raise NotFound('Lieu introuvable.')
        if not service.can_manage_photos(request.user, place):
            raise PermissionDenied('Seul le créateur du lieu peut y ajouter des photos.')
        serializer = ImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        photo = image_or_400(lambda image: service.add_photo(place, image), serializer.validated_data['image'])
        return Response(PhotoSerializer(photo, context={'request': request}).data, status=status.HTTP_201_CREATED)


class PlacePhotoDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['lieux'], responses={204: None})
    def delete(self, request, pk, photo_id):
        service = PlaceService()
        place = service.get_visible(pk, request.user)
        photo = service.get_photo(place, photo_id) if place else None
        if photo is None:
            raise NotFound('Photo introuvable.')
        if not service.can_manage_photos(request.user, place):
            raise PermissionDenied()
        service.delete_photo(photo)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PlaceCrowdAPIView(WriteThrottleMixin, APIView):
    """« C'est comment, là ? » : l'affluence vue sur place. Affichée pendant CROWD_REPORT_HOURS."""

    permission_classes = [IsAuthenticated]
    write_throttle_scope = 'reactions'

    @extend_schema(tags=['lieux'], request=CrowdReportSerializer, responses={201: CrowdStatusSerializer})
    def post(self, request, pk):
        place = published_place_or_404(pk)
        serializer = CrowdReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = PlaceService().report_crowd(place, request.user, serializer.validated_data['level'])
        return Response(
            CrowdStatusSerializer({'crowd_level': report.level, 'crowd_reported_at': report.created_at}).data,
            status=status.HTTP_201_CREATED,
        )


class FavoriteAPIView(APIView):
    """PUT ajoute le lieu aux favoris, DELETE l'en retire. Les deux sont idempotents."""

    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['favoris'], request=None, responses={204: None})
    def put(self, request, pk):
        FavoriteService().add(request.user, published_place_or_404(pk))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(tags=['favoris'], responses={204: None})
    def delete(self, request, pk):
        place = PlaceService().get_visible(pk, request.user)
        if place is not None:
            FavoriteService().remove(request.user, place)
        return Response(status=status.HTTP_204_NO_CONTENT)


# Avis


@extend_schema_view(
    get=extend_schema(tags=['avis']),
    post=extend_schema(tags=['avis'], request=ReviewWriteSerializer, responses={201: ReviewSerializer}),
)
class PlaceReviewListCreateAPIView(WriteThrottleMixin, generics.ListCreateAPIView):
    """
    GET : avis publiés d'un lieu, du plus récent au plus ancien (paginé).
    POST : laisser un avis. Au plus 3 par personne et par lieu, avis masqués compris.
    """

    permission_classes = [IsAuthenticatedOrReadOnly]
    serializer_class = ReviewSerializer

    def get_queryset(self):
        return ReviewService().list_published_for_place(published_place_or_404(self.kwargs['pk']), self.request.user)

    def create(self, request, *args, **kwargs):
        place = published_place_or_404(kwargs['pk'])
        serializer = ReviewWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = ReviewService().create_review(author=request.user, place=place, **serializer.validated_data)
        return Response(ReviewSerializer(review, context={'request': request}).data, status=status.HTTP_201_CREATED)


class ReviewDetailAPIView(WriteThrottleMixin, APIView):
    """GET : un avis publié. PATCH, DELETE : son auteur."""

    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_own_review(self, pk):
        review = ReviewService().get_by_author(pk, self.request.user)
        if review is None:
            raise NotFound('Avis introuvable.')
        return review

    @extend_schema(tags=['avis'], responses={200: ReviewSerializer})
    def get(self, request, pk):
        review = ReviewService().get_published(pk, request.user)
        if review is None:
            raise NotFound('Avis introuvable.')
        return Response(ReviewSerializer(review, context={'request': request}).data)

    @extend_schema(tags=['avis'], request=ReviewWriteSerializer, responses={200: MyReviewSerializer})
    def patch(self, request, pk):
        review = self.get_own_review(pk)
        serializer = ReviewWriteSerializer(review, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        review = ReviewService().update_review(review, **serializer.validated_data)
        return Response(MyReviewSerializer(review, context={'request': request}).data)

    @extend_schema(tags=['avis'], responses={204: None})
    def delete(self, request, pk):
        ReviewService().delete_review(self.get_own_review(pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReviewHungryAPIView(WriteThrottleMixin, APIView):
    """« J'ai faim » : PUT quand un avis donne envie d'y aller, DELETE pour le retirer. Idempotents."""

    permission_classes = [IsAuthenticated]
    write_throttle_scope = 'reactions'

    def _set(self, request, pk, hungry: bool):
        service = ReviewService()
        review = service.get_published(pk)
        if review is None:
            raise NotFound('Avis introuvable.')
        count = service.set_hungry(request.user, review, hungry)
        return Response(HungrySerializer({'hungry_count': count, 'i_am_hungry': hungry}).data)

    @extend_schema(tags=['avis'], request=None, responses={200: HungrySerializer})
    def put(self, request, pk):
        return self._set(request, pk, True)

    @extend_schema(tags=['avis'], responses={200: HungrySerializer})
    def delete(self, request, pk):
        return self._set(request, pk, False)


class ReviewPhotoListAPIView(APIView):
    """Ajouter une photo à son avis. Envoi en multipart, champ « image »."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_scope = 'uploads'

    @extend_schema(tags=['avis'], request=ImageUploadSerializer, responses={201: PhotoSerializer})
    def post(self, request, pk):
        service = ReviewService()
        review = service.get_by_author(pk, request.user)
        if review is None:
            raise NotFound('Avis introuvable.')
        serializer = ImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        photo = image_or_400(lambda image: service.add_photo(review, image), serializer.validated_data['image'])
        return Response(PhotoSerializer(photo, context={'request': request}).data, status=status.HTTP_201_CREATED)


class ReviewPhotoDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['avis'], responses={204: None})
    def delete(self, request, pk, photo_id):
        service = ReviewService()
        review = service.get_by_author(pk, request.user)
        photo = service.get_photo(review, photo_id) if review else None
        if photo is None:
            raise NotFound('Photo introuvable.')
        service.delete_photo(photo)
        return Response(status=status.HTTP_204_NO_CONTENT)


# Signalements


class ReportCreateAPIView(APIView):
    """Signaler un lieu (fermé, infos fausses...) ou un avis (contenu inapproprié, spam...)."""

    permission_classes = [IsAuthenticated]
    throttle_scope = 'reports'

    @extend_schema(tags=['signalements'], request=ReportCreateSerializer, responses={201: ReportSerializer})
    def post(self, request):
        serializer = ReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        target = {}
        if 'review' in data:
            review = ReviewService().get_published(data['review'])
            if review is None:
                raise NotFound('Avis introuvable.')
            target['review'] = review
        else:
            target['place'] = published_place_or_404(data['place'])
        report = ReportService().create_report(
            reporter=request.user, reason=data['reason'], details=data.get('details', ''), **target,
        )
        return Response(ReportSerializer(report).data, status=status.HTTP_201_CREATED)


# Contenus de l'utilisateur connecté


@extend_schema(tags=['compte'])
class MyPlacesAPIView(generics.ListAPIView):
    """Lieux proposés par l'utilisateur, avec leur statut de modération."""

    serializer_class = MyPlaceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return PlaceService().list_created_by(self.request.user)


@extend_schema(tags=['compte'])
class MyReviewsAPIView(generics.ListAPIView):
    serializer_class = MyReviewSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return ReviewService().list_by_author(self.request.user)


@extend_schema(tags=['favoris'])
class MyFavoritesAPIView(generics.ListAPIView):
    serializer_class = PlaceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return PlaceService().list_favorites_of(self.request.user)


@extend_schema(tags=['bons-plans'], responses={200: OfferSerializer(many=True)})
class OfferListAPIView(generics.ListAPIView):
    """Bons plans en cours (publiés, avec image, sur un lieu publié)."""

    serializer_class = OfferSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        return OfferService().list_active()
