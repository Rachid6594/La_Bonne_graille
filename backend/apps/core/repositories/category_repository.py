from django.db.models import Count, Q

from apps.core.models import Category, Place

from .base import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    @property
    def model(self) -> type[Category]:
        return Category

    def with_place_count(self, queryset=None):
        """Ajoute place_count (lieux publiés), le « nombreLieux » du diagramme."""
        queryset = self.model.objects.all() if queryset is None else queryset
        published = Q(place_links__place__status=Place.Status.PUBLISHED)
        return queryset.annotate(
            place_count=Count('place_links', filter=published),
        ).order_by(*self.model._meta.ordering)

    def list_active_with_place_count(self):
        return self.with_place_count(self.model.objects.filter(is_active=True))

    def by_slugs(self, slugs, active_only: bool = True) -> dict[str, Category]:
        queryset = self.model.objects.filter(slug__in=slugs)
        if active_only:
            queryset = queryset.filter(is_active=True)
        return {category.slug: category for category in queryset}

    def set_active(self, ids, is_active: bool) -> int:
        return self.by_ids(ids).update(is_active=is_active)

    def is_used(self, category) -> bool:
        return category.place_links.exists()
