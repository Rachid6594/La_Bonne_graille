from django.utils import timezone

from apps.core.models import Offer, Place

from .base import BaseRepository


class OfferRepository(BaseRepository[Offer]):
    @property
    def model(self) -> type[Offer]:
        return Offer

    def list_admin(self):
        return self.model.objects.select_related('place').all()

    def list_active(self):
        """Bons plans publiés, en cours, sur un lieu publié."""
        now = timezone.now()
        return self.model.objects.select_related('place').filter(
            status=Offer.Status.PUBLISHED,
            starts_at__lte=now,
            ends_at__gt=now,
            place__status=Place.Status.PUBLISHED,
            image__gt='',
        )

    def list_active_for_place(self, place):
        now = timezone.now()
        return self.model.objects.filter(
            place=place,
            status=Offer.Status.PUBLISHED,
            starts_at__lte=now,
            ends_at__gt=now,
            image__gt='',
        )

    def set_status(self, ids, status: str) -> int:
        return self.by_ids(ids).update(status=status)
