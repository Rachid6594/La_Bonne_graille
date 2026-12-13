from uuid import UUID

from apps.core.models import Place
from apps.core.repositories import PlaceRepository


class PlaceService:
    """Logique métier : orchestre les repositories, sans toucher l'ORM directement."""

    def __init__(self, repository: PlaceRepository | None = None) -> None:
        self.repository = repository or PlaceRepository()

    def list_places(self, published_only: bool = True):
        if published_only:
            return self.repository.list_published()
        return self.repository.list_all()

    def list_for_map(self):
        return self.repository.list_for_map()

    def get_place(self, place_id: UUID | str) -> Place | None:
        return self.repository.get_published(place_id)

    def get_place_by_slug(self, slug: str) -> Place | None:
        return self.repository.get_published_by_slug(slug)

    def create_place(self, created_by=None, **data) -> Place:
        # Un lieu proposé reste en attente jusqu'à validation par un admin.
        return self.repository.create(created_by=created_by, status=Place.Status.PENDING, **data)

    def search(self, query: str):
        return self.repository.search_by_name(query)
