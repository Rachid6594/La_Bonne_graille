from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point, Polygon
from django.contrib.gis.measure import D
from django.db.models import Avg, Count, Exists, IntegerField, OuterRef, Prefetch, Q, Subquery, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core.models import CrowdReport, Favorite, Place, PlaceCategory, PlacePhoto, Report, Review

from .base import BaseRepository


def _category_links(active_only: bool = True):
    links = PlaceCategory.objects.select_related('category').order_by('-is_primary', 'category__display_order')
    return links.filter(category__is_active=True) if active_only else links


class PlaceRepository(BaseRepository[Place]):
    @property
    def model(self) -> type[Place]:
        return Place

    def with_stats(self, queryset=None):
        """Ajoute average_rating et review_count (avis publiés) et la dernière affluence signalée."""
        queryset = self.model.objects.all() if queryset is None else queryset
        published = Q(reviews__status=Review.Status.PUBLISHED)
        since = timezone.now() - timedelta(hours=settings.CROWD_REPORT_HOURS)
        crowd = CrowdReport.objects.filter(place=OuterRef('pk'), created_at__gte=since).order_by('-created_at')
        # Django ignore Meta.ordering quand la requête agrège : on le remet explicitement.
        return queryset.annotate(
            average_rating=Avg('reviews__rating', filter=published),
            review_count=Count('reviews', filter=published),
            crowd_level=Subquery(crowd.values('level')[:1]),
            crowd_reported_at=Subquery(crowd.values('created_at')[:1]),
        ).order_by(*self.model._meta.ordering)

    def with_details(self, queryset, active_categories_only: bool = True):
        """Précharge catégories (principale en premier) et photos pour éviter une requête par lieu."""
        return queryset.prefetch_related(
            Prefetch('category_links', queryset=_category_links(active_categories_only)),
            'photos',
        )

    def with_is_favorite(self, queryset, user):
        if user is None or not user.is_authenticated:
            return queryset.annotate(is_favorite=Value(False))
        return queryset.annotate(
            is_favorite=Exists(Favorite.objects.filter(user=user, place=OuterRef('pk'))),
        )

    def with_open_report_count(self, queryset):
        # Sous-requête : une jointure fausserait la moyenne des notes calculée par with_stats.
        open_reports = (
            Report.objects.filter(place=OuterRef('pk'), review__isnull=True, status=Report.Status.OPEN)
            .values('place')
            .annotate(total=Count('pk'))
            .values('total')
        )
        return queryset.annotate(
            open_report_count=Coalesce(Subquery(open_reports, output_field=IntegerField()), 0),
        )

    def list_all(self):
        return self.with_stats()

    def list_published(self):
        return self.with_stats(self.model.objects.filter(status=Place.Status.PUBLISHED))

    def get_published(self, pk: UUID | str) -> Place | None:
        return self.list_published().filter(pk=pk).first()

    def get_published_by_slug(self, slug: str) -> Place | None:
        return self.with_details(self.list_published().filter(slug=slug)).first()

    def get_visible(self, pk: UUID | str, user, include_all: bool = False) -> Place | None:
        """Lieu publié, ou lieu non publié de son propre créateur (ou n'importe lequel avec include_all)."""
        visible = Q(status=Place.Status.PUBLISHED)
        if include_all:
            visible = Q()
        elif user is not None and user.is_authenticated:
            visible |= Q(created_by=user)
        queryset = self.with_stats(self.model.objects.filter(visible, pk=pk))
        return self.with_details(self.with_is_favorite(queryset, user)).first()

    def search_published(
        self, *, category: str = '', query: str = '', city: str = '',
        near: Point | None = None, radius_m: int | None = None,
    ):
        """Lieux publiés filtrés. Avec `near`, seuls ceux à moins de `radius_m` mètres, du plus proche au plus loin."""
        queryset = self.model.objects.filter(status=Place.Status.PUBLISHED)
        if category:
            # Une catégorie désactivée n'existe plus pour les utilisateurs, même par son slug.
            queryset = queryset.filter(
                category_links__category__slug=category, category_links__category__is_active=True,
            )
        if query:
            # unaccent : « braise » trouve « braisé », « Tanti » trouve « Tantie ».
            queryset = queryset.filter(
                Q(name__unaccent__icontains=query)
                | Q(district__unaccent__icontains=query)
                | Q(address__unaccent__icontains=query)
            )
        if city:
            queryset = queryset.filter(city__unaccent__iexact=city)
        queryset = self.with_stats(queryset)
        if near is not None:
            queryset = (
                queryset.filter(location__dwithin=(near, D(m=radius_m)))
                .annotate(distance=Distance('location', near))
                .order_by('distance')
            )
        return self.with_details(queryset)

    def list_for_map(self, bbox: tuple[float, float, float, float] | None = None):
        """
        Lieux publiés avec leurs catégories actives préchargées (la principale donne couleur et icône).
        `bbox` (longitude min, latitude min, longitude max, latitude max) limite à la zone affichée.
        """
        queryset = self.list_published()
        if bbox is not None:
            area = Polygon.from_bbox(bbox)
            area.srid = 4326
            queryset = queryset.filter(location__intersects=area)
        return queryset.prefetch_related(Prefetch('category_links', queryset=_category_links()))

    def list_for_admin_map(self, bbox: tuple[float, float, float, float] | None = None):
        """Tous les lieux (y compris PENDING / HIDDEN) pour la carte backoffice."""
        queryset = self.model.objects.all()
        if bbox is not None:
            area = Polygon.from_bbox(bbox)
            area.srid = 4326
            queryset = queryset.filter(location__intersects=area)
        queryset = self.with_stats(queryset)
        return queryset.prefetch_related(
            Prefetch('category_links', queryset=_category_links(active_only=False)),
        )

    def list_created_by(self, user):
        return self.with_details(self.with_stats(self.model.objects.filter(created_by=user)))

    def list_favorites_of(self, user):
        queryset = self.model.objects.filter(favorited_by__user=user, status=Place.Status.PUBLISHED)
        return self.with_details(self.with_stats(queryset))

    def admin_search(self, *, status: str = '', query: str = '', city: str = ''):
        queryset = self.model.objects.select_related('created_by')
        if status:
            queryset = queryset.filter(status=status)
        if query:
            queryset = queryset.filter(
                Q(name__unaccent__icontains=query)
                | Q(district__unaccent__icontains=query)
                | Q(created_by__pseudo__icontains=query)
            )
        if city:
            queryset = queryset.filter(city__iexact=city)
        queryset = self.with_open_report_count(self.with_stats(queryset))
        return self.with_details(queryset, active_categories_only=False)

    def set_status(self, place_ids, status: str) -> int:
        return self.model.objects.filter(pk__in=place_ids).update(status=status)

    def replace_categories(self, place: Place, categories, primary) -> None:
        PlaceCategory.objects.filter(place=place).delete()
        PlaceCategory.objects.bulk_create([
            PlaceCategory(place=place, category=category, is_primary=category.pk == primary.pk)
            for category in categories
        ])

    def report_crowd(self, place, user, level: str) -> CrowdReport:
        """Garde une seule affluence par personne et par lieu : la plus récente."""
        CrowdReport.objects.filter(place=place, user=user).delete()
        return CrowdReport.objects.create(place=place, user=user, level=level)

    def count_photos(self, place) -> int:
        return PlacePhoto.objects.filter(place=place).count()

    def create_photo(self, place, content, order: int) -> PlacePhoto:
        photo = PlacePhoto(place=place, order=order)
        photo.image.save(content.name, content, save=False)
        photo.save()
        return photo

    def get_photo(self, place, photo_id) -> PlacePhoto | None:
        return PlacePhoto.objects.filter(place=place, pk=photo_id).first()

    def search_by_name(self, query: str):
        return self.list_published().filter(name__unaccent__icontains=query)
