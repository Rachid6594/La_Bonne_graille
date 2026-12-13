from django.db.models import Count, Q

from apps.core.models import Category, Place

from .base import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    @property
    def model(self) -> type[Category]:
        return Category

    def list_active_with_place_count(self):
        """Catégories actives avec place_count (lieux publiés), le « nombreLieux » du diagramme."""
        published = Q(place_links__place__status=Place.Status.PUBLISHED)
        return self.model.objects.filter(is_active=True).annotate(
            place_count=Count('place_links', filter=published),
        ).order_by(*self.model._meta.ordering)
