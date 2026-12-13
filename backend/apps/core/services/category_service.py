from apps.core.repositories import CategoryRepository


class CategoryService:
    def __init__(self, repository: CategoryRepository | None = None) -> None:
        self.repository = repository or CategoryRepository()

    def list_for_filters(self):
        """Catégories actives qui ont au moins un lieu publié."""
        return self.repository.list_active_with_place_count().filter(place_count__gt=0)
