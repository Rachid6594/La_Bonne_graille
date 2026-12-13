from apps.core.models import Place
from apps.core.repositories import PlaceRepository


class PlaceService:
    """Logique métier : orchestre les repositories, sans toucher l'ORM directement."""

    def __init__(self, repository: PlaceRepository | None = None) -> None:
        self.repository = repository or PlaceRepository()

    def list_places(self, active_only: bool = True):
        if active_only:
            return self.repository.list_active()
        return self.repository.list_all()

    def get_place(self, place_id: int) -> Place | None:
        return self.repository.get_by_id(place_id)

    def create_place(self, **data) -> Place:
        return self.repository.create(**data)

    def search(self, query: str):
        return self.repository.search_by_name(query)
