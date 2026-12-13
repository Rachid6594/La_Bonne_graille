from django.db import transaction

from apps.core.exceptions import DomainError
from apps.core.images import process_image
from apps.core.repositories import CategoryRepository
from apps.core.signals import delete_after_commit
from apps.core.svg import clean_svg


class CategoryInUse(DomainError):
    pass


class CategoryService:
    def __init__(self, repository: CategoryRepository | None = None) -> None:
        self.repository = repository or CategoryRepository()

    def list_for_filters(self):
        """Catégories actives qui ont au moins un lieu publié."""
        return self.repository.list_active_with_place_count().filter(place_count__gt=0)

    def list_active(self):
        """Toutes les catégories actives (choix proposés quand on ajoute un lieu)."""
        return self.repository.list_active_with_place_count()

    def list_all(self):
        return self.repository.with_place_count()

    def get(self, pk):
        return self.repository.with_place_count().filter(pk=pk).first()

    def create(self, image=None, **data):
        category = self.repository.create(**data)
        if image is not None:
            self.set_image(category, image)
        return category

    def update(self, category, **data):
        return self.repository.update(category, **data)

    @transaction.atomic
    def set_image(self, category, uploaded):
        content = process_image(uploaded)
        if category.image:
            delete_after_commit(category.image)
        category.image.save(content.name, content, save=False)
        category.save(update_fields=['image'])
        return category

    def remove_image(self, category):
        if category.image:
            delete_after_commit(category.image)
            category.image = ''
            category.save(update_fields=['image'])
        return category

    @transaction.atomic
    def set_icon_file(self, category, uploaded):
        """Icône SVG propre à la catégorie (nettoyée), à la place de celle de la bibliothèque."""
        content = clean_svg(uploaded)
        if category.icon_file:
            delete_after_commit(category.icon_file)
        category.icon_file.save(content.name, content, save=False)
        category.save(update_fields=['icon_file'])
        return category

    def remove_icon_file(self, category):
        if category.icon_file:
            delete_after_commit(category.icon_file)
            category.icon_file = ''
            category.save(update_fields=['icon_file'])
        return category

    def set_active(self, category_ids, is_active: bool) -> int:
        return self.repository.set_active(category_ids, is_active)

    def delete_unused(self, category_ids) -> tuple[int, list[str]]:
        """Supprime celles qu'aucun lieu n'utilise ; renvoie leur nombre et le nom des catégories gardées."""
        deleted, kept = 0, []
        for category in self.repository.by_ids(category_ids):
            if self.repository.is_used(category):
                kept.append(category.name)
            else:
                self.repository.delete(category)
                deleted += 1
        return deleted, kept

    def delete(self, category) -> None:
        # PlaceCategory.category est en PROTECT : on prévient plutôt que de laisser l'erreur SQL remonter.
        if self.repository.is_used(category):
            raise CategoryInUse('Catégorie utilisée par des lieux : désactive-la plutôt que de la supprimer.')
        self.repository.delete(category)
