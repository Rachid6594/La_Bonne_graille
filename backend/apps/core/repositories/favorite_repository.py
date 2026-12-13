from apps.core.models import Favorite

from .base import BaseRepository


class FavoriteRepository(BaseRepository[Favorite]):
    @property
    def model(self) -> type[Favorite]:
        return Favorite

    def add(self, user, place) -> Favorite:
        favorite, _ = self.model.objects.get_or_create(user=user, place=place)
        return favorite

    def remove(self, user, place) -> None:
        self.model.objects.filter(user=user, place=place).delete()
