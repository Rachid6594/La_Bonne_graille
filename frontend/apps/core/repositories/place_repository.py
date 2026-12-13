from apps.core.models import Place

from .base import BaseRepository


class PlaceRepository(BaseRepository[Place]):
    @property
    def model(self) -> type[Place]:
        return Place

    def list_active(self):
        return self.model.objects.filter(is_active=True)

    def search_by_name(self, query: str):
        return self.model.objects.filter(name__icontains=query, is_active=True)
