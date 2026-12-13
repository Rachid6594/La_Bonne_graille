from apps.core.repositories import FavoriteRepository


class FavoriteService:
    def __init__(self, repository: FavoriteRepository | None = None) -> None:
        self.repository = repository or FavoriteRepository()

    def add(self, user, place):
        return self.repository.add(user, place)

    def remove(self, user, place) -> None:
        self.repository.remove(user, place)
