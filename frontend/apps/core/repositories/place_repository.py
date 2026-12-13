from uuid import UUID

from django.db.models import Avg, Count, Q

from apps.core.models import Place, Review

from .base import BaseRepository


class PlaceRepository(BaseRepository[Place]):
    @property
    def model(self) -> type[Place]:
        return Place

    def with_stats(self, queryset=None):
        """Ajoute average_rating et review_count, calculés sur les avis publiés."""
        queryset = self.model.objects.all() if queryset is None else queryset
        published = Q(reviews__status=Review.Status.PUBLISHED)
        return queryset.annotate(
            average_rating=Avg('reviews__rating', filter=published),
            review_count=Count('reviews', filter=published),
        )

    def list_all(self):
        return self.with_stats()

    def list_published(self):
        return self.with_stats(self.model.objects.filter(status=Place.Status.PUBLISHED))

    def get_published(self, pk: UUID | str) -> Place | None:
        return self.list_published().filter(pk=pk).first()

    def search_by_name(self, query: str):
        return self.list_published().filter(name__icontains=query)
