from uuid import UUID

from django.db.models import Avg, Count, Prefetch, Q

from apps.core.models import Place, PlaceCategory, Review

from .base import BaseRepository


class PlaceRepository(BaseRepository[Place]):
    @property
    def model(self) -> type[Place]:
        return Place

    def with_stats(self, queryset=None):
        """Ajoute average_rating et review_count, calculés sur les avis publiés."""
        queryset = self.model.objects.all() if queryset is None else queryset
        published = Q(reviews__status=Review.Status.PUBLISHED)
        # Django ignore Meta.ordering quand la requête agrège : on le remet explicitement.
        return queryset.annotate(
            average_rating=Avg('reviews__rating', filter=published),
            review_count=Count('reviews', filter=published),
        ).order_by(*self.model._meta.ordering)

    def list_all(self):
        return self.with_stats()

    def list_published(self):
        return self.with_stats(self.model.objects.filter(status=Place.Status.PUBLISHED))

    def get_published(self, pk: UUID | str) -> Place | None:
        return self.list_published().filter(pk=pk).first()

    def get_published_by_slug(self, slug: str) -> Place | None:
        links = PlaceCategory.objects.select_related('category').order_by('-is_primary', 'category__display_order')
        return (
            self.list_published()
            .filter(slug=slug)
            .prefetch_related('photos', Prefetch('category_links', queryset=links))
            .first()
        )

    def list_for_map(self):
        """Lieux publiés avec leurs catégories actives préchargées (la principale donne couleur et sticker)."""
        links = PlaceCategory.objects.select_related('category').filter(category__is_active=True)
        return self.list_published().prefetch_related(Prefetch('category_links', queryset=links))

    def search_by_name(self, query: str):
        return self.list_published().filter(name__icontains=query)
