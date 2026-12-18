from django.conf import settings
from django.contrib.gis.geos import Point
from rest_framework import serializers

from apps.accounts.serializers import PublicUserSerializer, absolute_media_url
from apps.core.icons import DEFAULT_ICON, library_icon_url, library_keys
from apps.core.models import Category, CrowdReport, MapSettings, Offer, Place, Report, Review


def _request(serializer):
    return serializer.context.get('request')


def _rounded(value):
    return round(value, 1) if value is not None else None


# Catégories


def absolute_url(request, url: str) -> str:
    return request.build_absolute_uri(url) if request is not None else url


class CategorySerializer(serializers.ModelSerializer):
    icon_url = serializers.SerializerMethodField(help_text='Icône SVG en couleur à afficher pour la catégorie')
    image_url = serializers.SerializerMethodField()
    place_count = serializers.IntegerField(read_only=True, default=0, help_text='Lieux publiés')
    rating_unit = serializers.CharField(max_length=40, help_text='Unité de note au singulier (groin, thon…)')
    rating_criteria = serializers.ListField(
        child=serializers.CharField(max_length=40),
        help_text="Critères détaillés affichés dans l'appli",
    )
    rating_verdicts = serializers.ListField(
        child=serializers.CharField(max_length=80),
        help_text='Cinq verdicts, notes 1 à 5',
    )

    class Meta:
        model = Category
        fields = [
            'id', 'slug', 'name', 'icon', 'icon_url', 'color', 'image_url', 'place_count',
            'rating_unit', 'rating_criteria', 'rating_verdicts',
        ]

    def get_icon_url(self, category) -> str:
        return absolute_url(_request(self), category.icon_url)

    def get_image_url(self, category) -> str | None:
        return absolute_media_url(_request(self), category.image)

    def validate_rating_criteria(self, value):
        cleaned = [str(v).strip() for v in value if str(v).strip()]
        if not cleaned:
            raise serializers.ValidationError('Indique au moins un critère.')
        if len(cleaned) > 8:
            raise serializers.ValidationError('8 critères maximum.')
        return cleaned

    def validate_rating_verdicts(self, value):
        cleaned = [str(v).strip() for v in value if str(v).strip()]
        if len(cleaned) != 5:
            raise serializers.ValidationError('Exactement 5 verdicts (notes 1 à 5).')
        return cleaned


class AdminCategorySerializer(CategorySerializer):
    icon = serializers.ChoiceField(choices=[], required=False, help_text='Clé de la bibliothèque (GET /api/admin/category-icons/)')
    has_custom_icon = serializers.SerializerMethodField(help_text='Un SVG envoyé remplace l\'icône de la bibliothèque')

    class Meta(CategorySerializer.Meta):
        fields = CategorySerializer.Meta.fields + ['has_custom_icon', 'display_order', 'is_active']
        read_only_fields = ['id']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['icon'].choices = library_keys()
        # Sans thème de notation envoyé, la catégorie prend celui par défaut du modèle.
        for name in ('rating_unit', 'rating_criteria', 'rating_verdicts'):
            self.fields[name].required = False

    def get_has_custom_icon(self, category) -> bool:
        return bool(category.icon_file)


class IconUploadSerializer(serializers.Serializer):
    icon_file = serializers.FileField(help_text='Fichier SVG ou PNG')


class IconLibrarySerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()
    url = serializers.CharField()


class MapAppearanceSerializer(serializers.Serializer):
    """Apparence carte (icône « moi » à la position GPS)."""

    user_location_icon_url = serializers.SerializerMethodField()
    has_custom_user_location_icon = serializers.SerializerMethodField()

    def get_user_location_icon_url(self, settings: MapSettings) -> str:
        return absolute_url(_request(self), settings.user_location_icon_url)

    def get_has_custom_user_location_icon(self, settings: MapSettings) -> bool:
        return bool(settings.user_location_icon)


class CategoryLinkSerializer(serializers.Serializer):
    """Catégorie d'un lieu (via PlaceCategory)."""

    slug = serializers.CharField(source='category.slug')
    name = serializers.CharField(source='category.name')
    icon_url = serializers.SerializerMethodField()
    color = serializers.CharField(source='category.color')
    image_url = serializers.SerializerMethodField(
        help_text="Image de l'accueil de la catégorie, à montrer quand le lieu n'a pas de photo",
    )
    rating_unit = serializers.CharField(source='category.rating_unit')
    rating_criteria = serializers.JSONField(source='category.rating_criteria')
    rating_verdicts = serializers.JSONField(source='category.rating_verdicts')
    is_primary = serializers.BooleanField()

    def get_icon_url(self, link) -> str:
        return absolute_url(_request(self), link.category.icon_url)

    def get_image_url(self, link) -> str | None:
        return absolute_media_url(_request(self), link.category.image)


class PhotoSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    image_url = serializers.SerializerMethodField()
    order = serializers.IntegerField()

    def get_image_url(self, photo) -> str | None:
        return absolute_media_url(_request(self), photo.image)


# Lieux


class PlaceSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Place
        fields = ['id', 'slug', 'name', 'status']


class PlaceSerializer(serializers.ModelSerializer):
    """Lieu dans une liste. Les catégories et photos doivent être préchargées (PlaceRepository.with_details)."""

    # Calculés par PlaceRepository (annotations).
    average_rating = serializers.SerializerMethodField()
    review_count = serializers.IntegerField(read_only=True, default=0)
    price_label = serializers.CharField(read_only=True)
    primary_category = serializers.SerializerMethodField()
    cover_url = serializers.SerializerMethodField()
    latitude = serializers.FloatField(read_only=True)
    longitude = serializers.FloatField(read_only=True)
    distance_m = serializers.SerializerMethodField(help_text='Distance en mètres, seulement avec ?lat=&lng=')
    # « C'est comment, là ? » : dernière affluence signalée, null au bout de CROWD_REPORT_HOURS.
    crowd_level = serializers.ChoiceField(
        CrowdReport.Level.choices, read_only=True, allow_null=True, default=None,
        help_text='Affluence signalée récemment : CALM, BUSY, FULL, ou null',
    )
    crowd_reported_at = serializers.DateTimeField(read_only=True, allow_null=True, default=None)

    class Meta:
        model = Place
        fields = [
            'id', 'slug', 'name', 'description', 'latitude', 'longitude', 'district', 'city',
            'price_level', 'price_label', 'average_rating', 'review_count', 'primary_category', 'cover_url',
            'distance_m', 'crowd_level', 'crowd_reported_at',
        ]

    def get_distance_m(self, place) -> int | None:
        distance = getattr(place, 'distance', None)
        return round(distance.m) if distance is not None else None

    def get_average_rating(self, place) -> float | None:
        return _rounded(getattr(place, 'average_rating', None))

    def get_primary_category(self, place) -> dict | None:
        links = list(place.category_links.all())
        primary = next((link for link in links if link.is_primary), links[0] if links else None)
        return CategoryLinkSerializer(primary, context=self.context).data if primary else None

    def get_cover_url(self, place) -> str | None:
        photos = list(place.photos.all())
        return absolute_media_url(_request(self), photos[0].image) if photos else None


class MyPlaceSerializer(PlaceSerializer):
    """Lieu proposé par l'utilisateur connecté : il voit aussi s'il est en attente ou rejeté."""

    class Meta(PlaceSerializer.Meta):
        fields = PlaceSerializer.Meta.fields + ['status', 'created_at']


class PlaceDetailSerializer(PlaceSerializer):
    categories = CategoryLinkSerializer(source='category_links', many=True, read_only=True)
    photos = PhotoSerializer(many=True, read_only=True)
    is_favorite = serializers.BooleanField(read_only=True, default=False)
    web_url = serializers.SerializerMethodField(help_text='Page publique partageable, si le lieu est publié')
    can_edit = serializers.SerializerMethodField()

    class Meta(PlaceSerializer.Meta):
        fields = PlaceSerializer.Meta.fields + [
            'address', 'phone', 'opening_hours', 'status', 'categories', 'photos',
            'is_favorite', 'web_url', 'can_edit', 'created_at', 'updated_at',
        ]

    def get_web_url(self, place) -> str | None:
        if place.status != Place.Status.PUBLISHED:
            return None
        request = _request(self)
        url = place.get_absolute_url()
        return request.build_absolute_uri(url) if request else url

    def get_can_edit(self, place) -> bool:
        from apps.core.services import PlaceService

        request = _request(self)
        user = getattr(request, 'user', None)
        return bool(user and user.is_authenticated and PlaceService.can_edit(user, place))


class PlaceWriteSerializer(serializers.ModelSerializer):
    """Proposition ou modification d'un lieu. Le statut est géré par la modération."""

    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)
    category_slugs = serializers.ListField(
        child=serializers.SlugField(), min_length=1, max_length=settings.MAX_CATEGORIES_PER_PLACE,
        help_text='Slugs des catégories (voir GET /api/categories/).',
    )
    primary_category = serializers.SlugField(
        required=False, allow_blank=True, help_text='Slug de la catégorie principale (la première par défaut).',
    )

    class Meta:
        model = Place
        fields = [
            'name', 'description', 'latitude', 'longitude', 'address', 'district', 'city', 'phone',
            'price_level', 'opening_hours', 'category_slugs', 'primary_category',
        ]

    def validate(self, attrs):
        has_lat, has_lng = 'latitude' in attrs, 'longitude' in attrs
        if has_lat != has_lng:
            raise serializers.ValidationError('Envoie latitude et longitude ensemble.')
        if has_lat:
            lat, lng = round(attrs.pop('latitude'), 6), round(attrs.pop('longitude'), 6)
            min_lng, min_lat, max_lng, max_lat = settings.PLACE_BOUNDS
            if not (min_lat <= lat <= max_lat and min_lng <= lng <= max_lng):
                raise serializers.ValidationError(
                    {'latitude': 'Ce point est en dehors du Burkina Faso. Latitude et longitude inversées ?'}
                )
            attrs['location'] = Point(lng, lat, srid=4326)
        return attrs


class AdminPlaceSerializer(PlaceDetailSerializer):
    created_by = PublicUserSerializer(read_only=True)
    open_report_count = serializers.IntegerField(read_only=True, default=0)

    class Meta(PlaceDetailSerializer.Meta):
        fields = PlaceDetailSerializer.Meta.fields + ['created_by', 'open_report_count']


class AdminPlaceWriteSerializer(PlaceWriteSerializer):
    class Meta(PlaceWriteSerializer.Meta):
        fields = PlaceWriteSerializer.Meta.fields + ['status']


# Avis


class ReviewSerializer(serializers.ModelSerializer):
    author = PublicUserSerializer(read_only=True)
    photos = PhotoSerializer(many=True, read_only=True)
    is_mine = serializers.SerializerMethodField()
    criteria = serializers.DictField(
        child=serializers.IntegerField(), read_only=True,
        help_text='Note de 1 à 5 par critère, par exemple {"Cuisson": 4}',
    )
    # Calculés par ReviewRepository.with_hungry.
    hungry_count = serializers.IntegerField(read_only=True, default=0, help_text='Personnes à qui l\'avis a donné faim')
    i_am_hungry = serializers.BooleanField(read_only=True, default=False, help_text='J\'ai dit « J\'ai faim » sur cet avis')

    class Meta:
        model = Review
        fields = [
            'id', 'place', 'author', 'rating', 'comment', 'criteria', 'photos', 'is_mine',
            'hungry_count', 'i_am_hungry', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'place', 'created_at', 'updated_at']

    def get_is_mine(self, review) -> bool:
        user = getattr(_request(self), 'user', None)
        return bool(user and user.is_authenticated and review.author_id == user.pk)


class ReviewWriteSerializer(serializers.ModelSerializer):
    criteria = serializers.DictField(
        child=serializers.IntegerField(min_value=1, max_value=5), required=False,
        help_text='Note de 1 à 5 par critère de la catégorie, par exemple {"Cuisson": 4}',
    )

    class Meta:
        model = Review
        fields = ['rating', 'comment', 'criteria']
        extra_kwargs = {'comment': {'max_length': 2000}}

    def validate_criteria(self, value):
        if len(value) > settings.MAX_REVIEW_CRITERIA:
            raise serializers.ValidationError(f'{settings.MAX_REVIEW_CRITERIA} critères maximum.')
        cleaned = {}
        for name, score in value.items():
            name = str(name).strip()
            if not name or len(name) > 40:
                raise serializers.ValidationError('Chaque critère a un nom de 40 caractères maximum.')
            cleaned[name] = score
        return cleaned


class HungrySerializer(serializers.Serializer):
    hungry_count = serializers.IntegerField(help_text='Personnes à qui l\'avis a donné faim')
    i_am_hungry = serializers.BooleanField()


class CrowdReportSerializer(serializers.Serializer):
    level = serializers.ChoiceField(CrowdReport.Level.choices, help_text='CALM, BUSY ou FULL')


class CrowdStatusSerializer(serializers.Serializer):
    crowd_level = serializers.ChoiceField(CrowdReport.Level.choices)
    crowd_reported_at = serializers.DateTimeField()


class MyReviewSerializer(ReviewSerializer):
    """Avis de l'utilisateur connecté : il voit aussi s'il a été masqué."""

    place = PlaceSummarySerializer(read_only=True)

    class Meta(ReviewSerializer.Meta):
        fields = ReviewSerializer.Meta.fields + ['status']


class AdminReviewSerializer(MyReviewSerializer):
    open_report_count = serializers.IntegerField(read_only=True, default=0)

    class Meta(MyReviewSerializer.Meta):
        fields = MyReviewSerializer.Meta.fields + ['open_report_count']


class BulkIdsSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.UUIDField(), min_length=1, max_length=200)


class AdminCategoryVisibilitySerializer(BulkIdsSerializer):
    is_active = serializers.BooleanField(help_text="false : la catégorie disparaît de l'appli et du site")


class AdminPlaceStatusSerializer(BulkIdsSerializer):
    status = serializers.ChoiceField(Place.Status.choices)


# Signalements


class ReportCreateSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(Report.Reason.choices)
    details = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    place = serializers.UUIDField(required=False, help_text='Lieu signalé (ou review)')
    review = serializers.UUIDField(required=False, help_text='Avis signalé (ou place)')

    def validate(self, attrs):
        if ('place' in attrs) == ('review' in attrs):
            raise serializers.ValidationError('Indique soit place, soit review.')
        return attrs


class ReportSerializer(serializers.ModelSerializer):
    reason_label = serializers.CharField(source='get_reason_display', read_only=True)

    class Meta:
        model = Report
        fields = ['id', 'reason', 'reason_label', 'details', 'place', 'review', 'status', 'created_at']


class AdminReportedReviewSerializer(serializers.ModelSerializer):
    author = PublicUserSerializer(read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'author', 'rating', 'comment', 'status', 'created_at']


class AdminReportSerializer(ReportSerializer):
    reporter = PublicUserSerializer(read_only=True)
    place = PlaceSummarySerializer(read_only=True)
    review = AdminReportedReviewSerializer(read_only=True)

    class Meta(ReportSerializer.Meta):
        fields = ReportSerializer.Meta.fields + ['reporter']


class ReportResolveSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        ['none', 'hide_review', 'hide_place', 'close_place'], default='none',
        help_text="Sanction appliquée : masquer l'avis, masquer le lieu, marquer le lieu fermé, ou rien.",
    )


class AdminTargetReportSerializer(ReportSerializer):
    """Signalement vu depuis la fiche de sa cible : la cible est déjà connue."""

    reporter = PublicUserSerializer(read_only=True)

    class Meta(ReportSerializer.Meta):
        fields = ['id', 'reason', 'reason_label', 'details', 'status', 'reporter', 'created_at']


class AdminReviewDetailSerializer(AdminReviewSerializer):
    reports = AdminTargetReportSerializer(source='admin_reports', many=True, read_only=True)

    class Meta(AdminReviewSerializer.Meta):
        fields = AdminReviewSerializer.Meta.fields + ['reports']


# Carte


# Bons plans


class OfferSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    place = PlaceSummarySerializer(read_only=True)
    place_url = serializers.SerializerMethodField()

    class Meta:
        model = Offer
        fields = [
            'id', 'title', 'description', 'discount_percent', 'image_url',
            'starts_at', 'ends_at', 'status', 'place', 'place_url',
        ]

    def get_image_url(self, offer) -> str | None:
        return absolute_media_url(_request(self), offer.image)

    def get_place_url(self, offer) -> str | None:
        url = offer.place.get_absolute_url()
        return absolute_url(_request(self), url)


class AdminOfferSerializer(OfferSerializer):
    place_id = serializers.UUIDField(source='place.id', read_only=True)

    class Meta(OfferSerializer.Meta):
        fields = OfferSerializer.Meta.fields + ['place_id']


class AdminOfferWriteSerializer(serializers.Serializer):
    place = serializers.UUIDField()
    title = serializers.CharField(required=False, allow_blank=True, max_length=150)
    description = serializers.CharField(required=False, allow_blank=True)
    discount_percent = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=100)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    status = serializers.ChoiceField(choices=Offer.Status.choices, required=False)


class AdminOfferStatusSerializer(BulkIdsSerializer):
    status = serializers.ChoiceField(Offer.Status.choices)


def places_to_geojson(places, *, include_status: bool = False) -> dict:
    """FeatureCollection pour la carte. Attend un queryset list_for_map / list_for_admin_map."""
    features = []
    for place in places:
        links = list(place.category_links.all())
        primary = next((link.category for link in links if link.is_primary), links[0].category if links else None)
        color = primary.color if primary else settings.MAP_DEFAULT_MARKER_COLOR
        # En admin : les lieux non publiés se distinguent (orange = en attente).
        if include_status and place.status == Place.Status.PENDING:
            color = '#E67E22'
        elif include_status and place.status != Place.Status.PUBLISHED:
            color = '#7F8C8D'
        label = place.name
        if include_status and place.status != Place.Status.PUBLISHED:
            label = f'{place.name} ({place.get_status_display()})'
        props = {
            'id': str(place.pk),
            'slug': place.slug,
            'name': label,
            'url': place.get_absolute_url(),
            'district': place.district,
            'city': place.city,
            'rating': _rounded(getattr(place, 'average_rating', None)),
            'review_count': getattr(place, 'review_count', 0) or 0,
            'categories': [link.category.slug for link in links],
            'category_name': primary.name if primary else '',
            'icon': primary.icon_url if primary else library_icon_url(DEFAULT_ICON),
            'color': color,
        }
        if include_status:
            props['status'] = place.status
        features.append({
            'type': 'Feature',
            'geometry': {'type': 'Point', 'coordinates': [float(place.longitude), float(place.latitude)]},
            'properties': props,
        })
    return {'type': 'FeatureCollection', 'features': features}
