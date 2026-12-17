from uuid import UUID

from django.conf import settings
from django.db import transaction

from apps.accounts.rbac import can_access_backoffice, user_has_perm
from apps.core.exceptions import DomainError
from apps.core.images import process_image
from apps.core.models import Place
from apps.core.repositories import CategoryRepository, PlaceRepository


class PlaceService:
    """Logique métier des lieux : orchestre les repositories, sans toucher l'ORM directement."""

    def __init__(self, repository: PlaceRepository | None = None, categories: CategoryRepository | None = None):
        self.repository = repository or PlaceRepository()
        self.categories = categories or CategoryRepository()

    # Lecture

    def list_places(self, published_only: bool = True):
        if published_only:
            return self.repository.list_published()
        return self.repository.list_all()

    def search_published(self, *, category: str = '', query: str = '', city: str = '', near=None, radius_m=None):
        if near is not None:
            radius_m = min(radius_m or settings.NEARBY_DEFAULT_RADIUS_M, settings.NEARBY_MAX_RADIUS_M)
        return self.repository.search_published(
            category=category, query=query, city=city, near=near, radius_m=radius_m,
        )

    def list_for_map(self, bbox=None):
        return self.repository.list_for_map(bbox)

    def list_for_admin_map(self, bbox=None):
        return self.repository.list_for_admin_map(bbox)

    def get_place(self, place_id: UUID | str) -> Place | None:
        return self.repository.get_published(place_id)

    def get_visible(self, place_id: UUID | str, user) -> Place | None:
        """Lieu publié ; son créateur le voit aussi en attente, un admin voit tout."""
        return self.repository.get_visible(place_id, user, include_all=self.is_admin(user))

    def get_place_by_slug(self, slug: str) -> Place | None:
        return self.repository.get_published_by_slug(slug)

    def list_created_by(self, user):
        return self.repository.list_created_by(user)

    def list_favorites_of(self, user):
        return self.repository.list_favorites_of(user)

    def report_crowd(self, place: Place, user, level: str):
        """« C'est comment, là ? » : la dernière affluence signalée remplace la précédente de cette personne."""
        return self.repository.report_crowd(place, user, level)

    def admin_search(self, **filters):
        return self.repository.admin_search(**filters)

    def search(self, query: str):
        return self.repository.search_by_name(query)

    # Droits

    @staticmethod
    def is_admin(user) -> bool:
        """Staff avec droit de mise à jour des lieux (ex. Super Admin)."""
        return can_access_backoffice(user) and user_has_perm(user, 'place', 'update')

    @staticmethod
    def can_edit(user, place: Place) -> bool:
        """Staff place.update, ou créateur tant que le lieu attend la validation."""
        if PlaceService.is_admin(user):
            return True
        return place.created_by_id == user.pk and place.status == Place.Status.PENDING

    @staticmethod
    def can_manage_photos(user, place: Place) -> bool:
        return PlaceService.is_admin(user) or place.created_by_id == user.pk

    # Écriture

    def resolve_categories(self, slugs: list[str], primary_slug: str = '', allow_inactive: bool = False):
        """
        Transforme des slugs en catégories (actives, sauf pour un admin) ;
        la principale est la première si elle n'est pas précisée.
        """
        slugs = list(dict.fromkeys(slugs))  # sans doublons, ordre conservé
        if not slugs:
            raise DomainError('Choisis au moins une catégorie.', field='category_slugs')
        if len(slugs) > settings.MAX_CATEGORIES_PER_PLACE:
            raise DomainError(
                f'{settings.MAX_CATEGORIES_PER_PLACE} catégories maximum.', field='category_slugs',
            )
        found = self.categories.by_slugs(slugs, active_only=not allow_inactive)
        unknown = [slug for slug in slugs if slug not in found]
        if unknown:
            raise DomainError(f'Catégorie inconnue : {", ".join(unknown)}.', field='category_slugs')
        primary_slug = primary_slug or slugs[0]
        if primary_slug not in found:
            raise DomainError('La catégorie principale doit faire partie des catégories.', field='primary_category')
        return [found[slug] for slug in slugs], found[primary_slug]

    @transaction.atomic
    def create_place(self, created_by=None, category_slugs=None, primary_category: str = '', **data) -> Place:
        # Un lieu proposé reste en attente jusqu'à validation par un admin.
        categories = self.resolve_categories(category_slugs, primary_category) if category_slugs is not None else None
        place = self.repository.create(created_by=created_by, status=Place.Status.PENDING, **data)
        if categories:
            self.repository.replace_categories(place, *categories)
        return place

    @transaction.atomic
    def update_place(
        self, place: Place, category_slugs=None, primary_category: str = '', allow_inactive: bool = False, **data,
    ) -> Place:
        categories = None
        if category_slugs is not None:
            categories = self.resolve_categories(category_slugs, primary_category, allow_inactive)
        self.repository.update(place, **data)
        if categories:
            self.repository.replace_categories(place, *categories)
        return place

    def set_status(self, place_ids, status: str) -> int:
        return self.repository.set_status(place_ids, status)

    def delete_place(self, place: Place) -> None:
        self.repository.delete(place)

    def delete_places(self, place_ids) -> int:
        """Suppression définitive, avec photos, avis et signalements."""
        return self.repository.delete_many(place_ids)

    def add_photo(self, place: Place, uploaded):
        count = self.repository.count_photos(place)
        if count >= settings.MAX_PHOTOS_PER_PLACE:
            raise DomainError(f'{settings.MAX_PHOTOS_PER_PLACE} photos maximum par lieu.')
        return self.repository.create_photo(place, process_image(uploaded), order=count)

    def get_photo(self, place: Place, photo_id):
        return self.repository.get_photo(place, photo_id)

    @staticmethod
    def delete_photo(photo) -> None:
        photo.delete()  # le fichier est supprimé par apps/core/signals.py
