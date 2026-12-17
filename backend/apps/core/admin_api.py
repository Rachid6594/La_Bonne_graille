"""
API d'administration utilisée par le backoffice React (/api/admin/...).
Les vues exigent les permissions CRUD RBAC (HasPermission) par ressource.
"""

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasPermission, IsStaffBackoffice
from apps.accounts.serializers import ImageUploadSerializer
from apps.core.icons import library
from apps.core.models import Place, Report, Review
from apps.core.serializers import (
    AdminCategorySerializer,
    AdminCategoryVisibilitySerializer,
    AdminOfferSerializer,
    AdminOfferStatusSerializer,
    AdminOfferWriteSerializer,
    AdminPlaceSerializer,
    AdminPlaceStatusSerializer,
    AdminPlaceWriteSerializer,
    AdminReportSerializer,
    AdminReviewDetailSerializer,
    AdminReviewSerializer,
    BulkIdsSerializer,
    IconLibrarySerializer,
    IconUploadSerializer,
    MapAppearanceSerializer,
    ReportResolveSerializer,
    absolute_url,
    places_to_geojson,
)
from apps.core.services import (
    CategoryService, MapSettingsService, OfferService, PlaceService, ReportService,
    ReviewService, StatsService,
)


class AdminAPIView(APIView):
    """Base staff ; les sous-classes fixent `required_permissions` + HasPermission."""

    permission_classes = [IsStaffBackoffice]


class AdminResourceAPIView(APIView):
    # Staff d'abord (exclut USER), puis permission CRUD fine.
    permission_classes = [IsStaffBackoffice, HasPermission]


class AdminDashboardAPIView(AdminAPIView):
    @extend_schema(tags=['admin'], responses={200: dict})
    def get(self, request):
        return Response(StatsService().dashboard())


# Lieux


@extend_schema_view(get=extend_schema(tags=['admin'], parameters=[
    OpenApiParameter('status', str, enum=Place.Status.values),
    OpenApiParameter('q', str, description='Nom, quartier ou pseudo du créateur'),
    OpenApiParameter('city', str),
]))
class AdminPlaceListAPIView(generics.ListAPIView):
    serializer_class = AdminPlaceSerializer
    permission_classes = [IsStaffBackoffice, HasPermission]
    required_permissions = {'GET': ('place', 'read')}

    def get_queryset(self):
        params = self.request.query_params
        return PlaceService().admin_search(
            status=params.get('status', ''), query=params.get('q', '').strip(), city=params.get('city', '').strip(),
        )


class AdminPlaceGeoJSONAPIView(AdminResourceAPIView):
    """Carte admin : tous les lieux, y compris non validés (PENDING, etc.)."""

    required_permissions = {'GET': ('place', 'read')}

    @extend_schema(tags=['admin'], responses={200: dict})
    def get(self, request):
        from apps.core.api import bbox_from

        places = PlaceService().list_for_admin_map(bbox_from(request.query_params))
        return Response(places_to_geojson(places, include_status=True))


class AdminPlaceDetailAPIView(AdminResourceAPIView):
    required_permissions = {
        'GET': ('place', 'read'),
        'PATCH': ('place', 'update'),
        'DELETE': ('place', 'delete'),
    }

    def get_place(self, pk):
        place = PlaceService().admin_search().filter(pk=pk).first()
        if place is None:
            raise NotFound('Lieu introuvable.')
        return place

    def detail_response(self, pk):
        return Response(AdminPlaceSerializer(self.get_place(pk), context={'request': self.request}).data)

    @extend_schema(tags=['admin'], responses={200: AdminPlaceSerializer})
    def get(self, request, pk):
        return self.detail_response(pk)

    @extend_schema(tags=['admin'], request=AdminPlaceWriteSerializer, responses={200: AdminPlaceSerializer})
    def patch(self, request, pk):
        place = self.get_place(pk)
        serializer = AdminPlaceWriteSerializer(place, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        # Un admin peut garder une catégorie désactivée depuis.
        PlaceService().update_place(place, allow_inactive=True, **serializer.validated_data)
        return self.detail_response(pk)

    @extend_schema(tags=['admin'], responses={204: None})
    def delete(self, request, pk):
        PlaceService().delete_place(self.get_place(pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


def bulk_data(request, serializer_class=BulkIdsSerializer) -> dict:
    """Corps des actions groupées : {"ids": [...]} et éventuellement un réglage."""
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class AdminPlaceDeleteAPIView(AdminResourceAPIView):
    """Supprimer plusieurs lieux, avec leurs photos, avis et signalements."""

    required_permissions = {'POST': ('place', 'delete')}

    @extend_schema(tags=['admin'], request=BulkIdsSerializer, responses={200: dict})
    def post(self, request):
        return Response({'deleted': PlaceService().delete_places(bulk_data(request)['ids'])})


class AdminPlaceStatusAPIView(AdminResourceAPIView):
    """Changer le statut de plusieurs lieux d'un coup (publier, rejeter, fermer)."""

    required_permissions = {'POST': ('place', 'update')}

    @extend_schema(tags=['admin'], request=AdminPlaceStatusSerializer, responses={200: dict})
    def post(self, request):
        serializer = AdminPlaceStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = PlaceService().set_status(serializer.validated_data['ids'], serializer.validated_data['status'])
        return Response({'updated': updated})


# Avis


@extend_schema_view(get=extend_schema(tags=['admin'], parameters=[
    OpenApiParameter('status', str, enum=Review.Status.values),
    OpenApiParameter('reported', str, enum=['any', 'many'], description='any : au moins un signalement ouvert ; many : au-delà du seuil'),
    OpenApiParameter('q', str, description='Commentaire, auteur ou lieu'),
    OpenApiParameter('place', str, description='Identifiant du lieu'),
]))
class AdminReviewListAPIView(generics.ListAPIView):
    """Avis triés par nombre de signalements ouverts, puis du plus récent au plus ancien."""

    serializer_class = AdminReviewSerializer
    permission_classes = [IsStaffBackoffice, HasPermission]
    required_permissions = {'GET': ('review', 'read')}

    def get_queryset(self):
        params = self.request.query_params
        place_id = params.get('place') or None
        if place_id:
            try:
                place_id = UUID(place_id)
            except ValueError as exc:
                raise ValidationError({'place': 'Identifiant invalide.'}) from exc
        return ReviewService().admin_search(
            status=params.get('status', ''), reported=params.get('reported', ''),
            query=params.get('q', '').strip(), place_id=place_id,
        )


class AdminReviewDetailAPIView(AdminResourceAPIView):
    """Un avis avec tous ses signalements (aucun si personne ne l'a signalé)."""

    required_permissions = {'GET': ('review', 'read')}

    @extend_schema(tags=['admin'], responses={200: AdminReviewDetailSerializer})
    def get(self, request, pk):
        review = ReviewService().admin_search().filter(pk=pk).first()
        if review is None:
            raise NotFound('Avis introuvable.')
        review.admin_reports = ReportService().list_for_review(review)
        return Response(AdminReviewDetailSerializer(review, context={'request': request}).data)


class AdminReviewModerationAPIView(AdminResourceAPIView):
    """Masquer (et clore leurs signalements) ou republier plusieurs avis."""

    required_permissions = {'POST': ('review', 'update')}
    moderation = ''

    @extend_schema(tags=['admin'], request=BulkIdsSerializer, responses={200: dict})
    def post(self, request):
        serializer = BulkIdsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = ReviewService()
        reviews = service.admin_search().filter(pk__in=serializer.validated_data['ids'])
        if self.moderation == 'hide':
            updated = service.hide_reviews(reviews)
        else:
            updated = service.publish_reviews(reviews)
        return Response({'updated': updated})


class AdminReviewDeleteAPIView(AdminResourceAPIView):
    """Supprimer plusieurs avis, avec leurs photos et signalements."""

    required_permissions = {'POST': ('review', 'delete')}

    @extend_schema(tags=['admin'], request=BulkIdsSerializer, responses={200: dict})
    def post(self, request):
        return Response({'deleted': ReviewService().delete_reviews(bulk_data(request)['ids'])})


class AdminReviewHideAPIView(AdminReviewModerationAPIView):
    moderation = 'hide'


class AdminReviewPublishAPIView(AdminReviewModerationAPIView):
    moderation = 'publish'


# Signalements


@extend_schema_view(get=extend_schema(tags=['admin'], parameters=[
    OpenApiParameter('status', str, enum=Report.Status.values),
    OpenApiParameter('target', str, enum=['place', 'review']),
]))
class AdminReportListAPIView(generics.ListAPIView):
    serializer_class = AdminReportSerializer
    permission_classes = [IsStaffBackoffice, HasPermission]
    required_permissions = {'GET': ('report', 'read')}

    def get_queryset(self):
        params = self.request.query_params
        return ReportService().admin_search(status=params.get('status', ''), target=params.get('target', ''))


class AdminReportActionAPIView(AdminResourceAPIView):
    required_permissions = {'POST': ('report', 'update')}

    def get_report(self, pk):
        report = ReportService().get(pk)
        if report is None:
            raise NotFound('Signalement introuvable.')
        return report

    def report_response(self, pk):
        return Response(AdminReportSerializer(self.get_report(pk), context={'request': self.request}).data)


class AdminReportResolveAPIView(AdminReportActionAPIView):
    """Traiter un signalement, avec une sanction éventuelle : masquer l'avis ou marquer le lieu fermé."""

    @extend_schema(tags=['admin'], request=ReportResolveSerializer, responses={200: AdminReportSerializer})
    def post(self, request, pk):
        serializer = ReportResolveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ReportService().resolve(self.get_report(pk), serializer.validated_data['action'])
        return self.report_response(pk)


class AdminReportBulkAPIView(AdminResourceAPIView):
    """Traiter (sans sanction) ou rejeter plusieurs signalements ; ceux déjà traités ne changent pas."""

    required_permissions = {'POST': ('report', 'update')}
    decision = ''

    @extend_schema(tags=['admin'], request=BulkIdsSerializer, responses={200: dict})
    def post(self, request):
        ids = bulk_data(request)['ids']
        service = ReportService()
        updated = service.resolve_many(ids) if self.decision == 'resolve' else service.reject_many(ids)
        return Response({'updated': updated})


@extend_schema_view(post=extend_schema(operation_id='admin_reports_bulk_resolve'))
class AdminReportBulkResolveAPIView(AdminReportBulkAPIView):
    decision = 'resolve'


@extend_schema_view(post=extend_schema(operation_id='admin_reports_bulk_reject'))
class AdminReportBulkRejectAPIView(AdminReportBulkAPIView):
    decision = 'reject'


class AdminReportRejectAPIView(AdminReportActionAPIView):
    """Signalement non fondé : rien n'est changé sur la cible."""

    @extend_schema(tags=['admin'], request=None, responses={200: AdminReportSerializer})
    def post(self, request, pk):
        ReportService().reject(self.get_report(pk))
        return self.report_response(pk)


# Catégories


@extend_schema_view(get=extend_schema(tags=['admin']), post=extend_schema(tags=['admin']))
class AdminCategoryListAPIView(generics.ListCreateAPIView):
    """Toutes les catégories, actives ou non. L'image s'envoie ensuite sur .../image/."""

    serializer_class = AdminCategorySerializer
    permission_classes = [IsStaffBackoffice, HasPermission]
    required_permissions = {
        'GET': ('category', 'read'),
        'POST': ('category', 'create'),
    }
    pagination_class = None

    def get_queryset(self):
        return CategoryService().list_all()

    def perform_create(self, serializer):
        serializer.instance = CategoryService().create(**serializer.validated_data)


class AdminCategoryVisibilityAPIView(AdminResourceAPIView):
    """Afficher ou masquer plusieurs catégories pour les utilisateurs."""

    required_permissions = {'POST': ('category', 'update')}

    @extend_schema(tags=['admin'], request=AdminCategoryVisibilitySerializer, responses={200: dict})
    def post(self, request):
        data = bulk_data(request, AdminCategoryVisibilitySerializer)
        return Response({'updated': CategoryService().set_active(data['ids'], data['is_active'])})


class AdminCategoryDeleteAPIView(AdminResourceAPIView):
    """Supprimer plusieurs catégories. Celles qu'un lieu utilise encore sont gardées et listées dans `kept`."""

    required_permissions = {'POST': ('category', 'delete')}

    @extend_schema(tags=['admin'], request=BulkIdsSerializer, responses={200: dict})
    def post(self, request):
        deleted, kept = CategoryService().delete_unused(bulk_data(request)['ids'])
        return Response({'deleted': deleted, 'kept': kept})


@extend_schema_view(
    get=extend_schema(tags=['admin']), patch=extend_schema(tags=['admin']), delete=extend_schema(tags=['admin']),
)
class AdminCategoryDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """DELETE renvoie 400 si la catégorie est encore utilisée : la désactiver à la place."""

    serializer_class = AdminCategorySerializer
    permission_classes = [IsStaffBackoffice, HasPermission]
    required_permissions = {
        'GET': ('category', 'read'),
        'PATCH': ('category', 'update'),
        'DELETE': ('category', 'delete'),
    }
    http_method_names = ['get', 'patch', 'delete']

    def get_queryset(self):
        return CategoryService().list_all()

    def perform_update(self, serializer):
        CategoryService().update(serializer.instance, **serializer.validated_data)

    def perform_destroy(self, instance):
        CategoryService().delete(instance)


class AdminCategoryImageAPIView(AdminResourceAPIView):
    required_permissions = {
        'POST': ('category', 'update'),
        'DELETE': ('category', 'update'),
    }
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_category(self, pk):
        category = CategoryService().get(pk)
        if category is None:
            raise NotFound('Catégorie introuvable.')
        return category

    def category_response(self, pk):
        return Response(AdminCategorySerializer(self.get_category(pk), context={'request': self.request}).data)

    @extend_schema(tags=['admin'], request=ImageUploadSerializer, responses={200: AdminCategorySerializer})
    def post(self, request, pk):
        category = self.get_category(pk)
        serializer = ImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            CategoryService().set_image(category, serializer.validated_data['image'])
        except DjangoValidationError as exc:
            raise ValidationError({'image': exc.messages}) from exc
        return self.category_response(pk)

    @extend_schema(tags=['admin'], responses={200: AdminCategorySerializer})
    def delete(self, request, pk):
        CategoryService().remove_image(self.get_category(pk))
        return self.category_response(pk)


class AdminCategoryIconAPIView(AdminCategoryImageAPIView):
    """Icône SVG propre à une catégorie. Sans elle, l'icône choisie dans la bibliothèque s'affiche."""

    @extend_schema(tags=['admin'], request=IconUploadSerializer, responses={200: AdminCategorySerializer})
    def post(self, request, pk):
        category = self.get_category(pk)
        serializer = IconUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            CategoryService().set_icon_file(category, serializer.validated_data['icon_file'])
        except DjangoValidationError as exc:
            raise ValidationError({'icon_file': exc.messages}) from exc
        return self.category_response(pk)

    @extend_schema(tags=['admin'], responses={200: AdminCategorySerializer})
    def delete(self, request, pk):
        CategoryService().remove_icon_file(self.get_category(pk))
        return self.category_response(pk)


class AdminCategoryIconLibraryAPIView(AdminResourceAPIView):
    """Icônes disponibles dans la bibliothèque (fichiers de static/icons/categories/)."""

    required_permissions = {'GET': ('category', 'read')}

    @extend_schema(tags=['admin'], responses={200: IconLibrarySerializer(many=True)})
    def get(self, request):
        icons = [{**icon, 'url': absolute_url(request, icon['url'])} for icon in library()]
        return Response(IconLibrarySerializer(icons, many=True).data)


class AdminMapAppearanceAPIView(AdminResourceAPIView):
    """Réglages d'apparence carte (icône position utilisateur)."""

    required_permissions = {'GET': ('category', 'read')}

    @extend_schema(tags=['admin'], responses={200: MapAppearanceSerializer})
    def get(self, request):
        settings = MapSettingsService().get()
        return Response(MapAppearanceSerializer(settings, context={'request': request}).data)


class AdminUserLocationIconAPIView(AdminResourceAPIView):
    """Upload / suppression de l'icône « moi » sur la carte."""

    parser_classes = [MultiPartParser, FormParser]
    required_permissions = {
        'POST': ('category', 'update'),
        'DELETE': ('category', 'update'),
    }

    @extend_schema(tags=['admin'], request=IconUploadSerializer, responses={200: MapAppearanceSerializer})
    def post(self, request):
        serializer = IconUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            settings = MapSettingsService().set_user_location_icon(
                serializer.validated_data['icon_file'],
            )
        except DjangoValidationError as exc:
            raise ValidationError({'icon_file': exc.messages}) from exc
        return Response(MapAppearanceSerializer(settings, context={'request': request}).data)

    @extend_schema(tags=['admin'], responses={200: MapAppearanceSerializer})
    def delete(self, request):
        settings = MapSettingsService().remove_user_location_icon()
        return Response(MapAppearanceSerializer(settings, context={'request': request}).data)


# Bons plans


@extend_schema_view(get=extend_schema(tags=['admin']), post=extend_schema(tags=['admin']))
class AdminOfferListAPIView(generics.ListCreateAPIView):
    """Bons plans : image + dates + lieu. L'image s'envoie ensuite sur .../image/."""

    serializer_class = AdminOfferSerializer
    permission_classes = [IsStaffBackoffice, HasPermission]
    required_permissions = {
        'GET': ('offer', 'read'),
        'POST': ('offer', 'create'),
    }
    pagination_class = None

    def get_queryset(self):
        return OfferService().list_admin()

    def create(self, request, *args, **kwargs):
        writer = AdminOfferWriteSerializer(data=request.data)
        writer.is_valid(raise_exception=True)
        offer = OfferService().create(**writer.validated_data)
        return Response(
            AdminOfferSerializer(offer, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )


class AdminOfferStatusAPIView(AdminResourceAPIView):
    required_permissions = {'POST': ('offer', 'update')}

    @extend_schema(tags=['admin'], request=AdminOfferStatusSerializer, responses={200: dict})
    def post(self, request):
        data = bulk_data(request, AdminOfferStatusSerializer)
        return Response({'updated': OfferService().set_status(data['ids'], data['status'])})


class AdminOfferDeleteAPIView(AdminResourceAPIView):
    required_permissions = {'POST': ('offer', 'delete')}

    @extend_schema(tags=['admin'], request=BulkIdsSerializer, responses={200: dict})
    def post(self, request):
        return Response({'deleted': OfferService().delete_many(bulk_data(request)['ids'])})


@extend_schema_view(
    get=extend_schema(tags=['admin']), patch=extend_schema(tags=['admin']), delete=extend_schema(tags=['admin']),
)
class AdminOfferDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AdminOfferSerializer
    permission_classes = [IsStaffBackoffice, HasPermission]
    required_permissions = {
        'GET': ('offer', 'read'),
        'PATCH': ('offer', 'update'),
        'DELETE': ('offer', 'delete'),
    }
    http_method_names = ['get', 'patch', 'delete']

    def get_queryset(self):
        return OfferService().list_admin()

    def update(self, request, *args, **kwargs):
        offer = self.get_object()
        writer = AdminOfferWriteSerializer(data=request.data, partial=True)
        writer.is_valid(raise_exception=True)
        OfferService().update(offer, **writer.validated_data)
        return Response(AdminOfferSerializer(self.get_object(), context={'request': request}).data)

    def perform_destroy(self, instance):
        OfferService().delete(instance)


class AdminOfferImageAPIView(AdminResourceAPIView):
    required_permissions = {
        'POST': ('offer', 'update'),
        'DELETE': ('offer', 'update'),
    }
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_offer(self, pk):
        offer = OfferService().get(pk)
        if offer is None:
            raise NotFound('Bon plan introuvable.')
        return offer

    def offer_response(self, pk):
        return Response(AdminOfferSerializer(self.get_offer(pk), context={'request': self.request}).data)

    @extend_schema(tags=['admin'], request=ImageUploadSerializer, responses={200: AdminOfferSerializer})
    def post(self, request, pk):
        offer = self.get_offer(pk)
        serializer = ImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            OfferService().set_image(offer, serializer.validated_data['image'])
        except DjangoValidationError as exc:
            raise ValidationError({'image': exc.messages}) from exc
        return self.offer_response(pk)

    @extend_schema(tags=['admin'], responses={200: AdminOfferSerializer})
    def delete(self, request, pk):
        OfferService().remove_image(self.get_offer(pk))
        return self.offer_response(pk)
