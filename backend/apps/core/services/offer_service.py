from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import DomainError
from apps.core.images import process_image
from apps.core.models import Offer, Place
from apps.core.repositories import OfferRepository, PlaceRepository
from apps.core.signals import delete_after_commit


class OfferService:
    def __init__(
        self,
        repository: OfferRepository | None = None,
        places: PlaceRepository | None = None,
    ) -> None:
        self.repository = repository or OfferRepository()
        self.places = places or PlaceRepository()

    def list_admin(self):
        return self.repository.list_admin()

    def list_active(self):
        return self.repository.list_active()

    def list_active_for_place(self, place):
        return self.repository.list_active_for_place(place)

    def get(self, pk):
        return self.repository.get_by_id(pk)

    def _resolve_place(self, place_id) -> Place:
        place = self.places.get_by_id(place_id)
        if place is None:
            raise DomainError('Lieu introuvable.', field='place')
        return place

    def _normalize(self, data: dict, place: Place | None = None) -> dict:
        payload = dict(data)
        if 'place' in payload and not isinstance(payload['place'], Place):
            payload['place'] = self._resolve_place(payload['place'])
            place = payload['place']
        if place and not payload.get('title'):
            payload['title'] = f'Bon plan · {place.name}'
        starts = payload.get('starts_at')
        ends = payload.get('ends_at')
        if starts is not None and ends is not None and ends <= starts:
            raise DomainError('La fin doit être après le début.', field='ends_at')
        return payload

    @transaction.atomic
    def create(self, image=None, **data) -> Offer:
        payload = self._normalize(data)
        place = payload['place']
        offer = self.repository.create(**payload)
        if image is not None:
            self.set_image(offer, image)
        return offer

    @transaction.atomic
    def update(self, offer: Offer, **data) -> Offer:
        payload = self._normalize(data, place=offer.place)
        return self.repository.update(offer, **payload)

    @transaction.atomic
    def set_image(self, offer: Offer, uploaded):
        content = process_image(uploaded)
        if offer.image:
            delete_after_commit(offer.image)
        offer.image.save(content.name, content, save=False)
        offer.save(update_fields=['image'])
        return offer

    def remove_image(self, offer: Offer):
        if offer.image:
            delete_after_commit(offer.image)
            offer.image = ''
            offer.save(update_fields=['image'])
        return offer

    def set_status(self, ids, status: str) -> int:
        if status not in Offer.Status.values:
            raise DomainError('Statut invalide.', field='status')
        return self.repository.set_status(ids, status)

    def delete(self, offer: Offer) -> None:
        self.repository.delete(offer)

    def delete_many(self, ids) -> int:
        return self.repository.delete_many(ids)

    def expire_past(self) -> int:
        """Passe en EXPIRED les bons plans publiés dont la fin est passée."""
        return self.repository.model.objects.filter(
            status=Offer.Status.PUBLISHED,
            ends_at__lte=timezone.now(),
        ).update(status=Offer.Status.EXPIRED)
