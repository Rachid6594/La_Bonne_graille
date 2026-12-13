from django.db import transaction

from apps.core.exceptions import DomainError
from apps.core.models import Place, Report
from apps.core.repositories import PlaceRepository, ReportRepository
from apps.core.services.review_service import ReviewService


class ReportService:
    """Signalements des utilisateurs et leur traitement par un admin."""

    RESOLVE_ACTIONS = ('none', 'hide_review', 'hide_place', 'close_place')
    PLACE_ACTIONS = {'hide_place': Place.Status.HIDDEN, 'close_place': Place.Status.CLOSED}

    def __init__(
        self,
        repository: ReportRepository | None = None,
        places: PlaceRepository | None = None,
        reviews: ReviewService | None = None,
    ) -> None:
        self.repository = repository or ReportRepository()
        self.places = places or PlaceRepository()
        self.reviews = reviews or ReviewService(report_repository=self.repository)

    def create_report(self, *, reporter, reason: str, details: str = '', place=None, review=None) -> Report:
        if (place is None) == (review is None):
            raise DomainError('Signale soit un lieu, soit un avis.')
        if review is not None:
            place = review.place  # on garde le lieu de l'avis pour le contexte dans le backoffice
        if review is not None and review.author_id == reporter.pk:
            raise DomainError('Tu ne peux pas signaler ton propre avis.')
        if self.repository.open_exists(reporter, place=place, review=review):
            raise DomainError('Tu as déjà signalé ceci, un admin va regarder.')
        return self.repository.create(reporter=reporter, reason=reason, details=details, place=place, review=review)

    def admin_search(self, **filters):
        return self.repository.admin_search(**filters)

    def list_for_review(self, review):
        """Tous les signalements d'un avis, ouverts ou non, du plus récent au plus ancien."""
        return self.repository.for_review(review)

    def get(self, pk):
        return self.repository.get_with_target(pk)

    @transaction.atomic
    def resolve(self, report: Report, action: str = 'none') -> Report:
        """Traite un signalement ouvert, en appliquant éventuellement une sanction sur la cible."""
        self._ensure_open(report)
        if action == 'hide_review':
            if report.review is None:
                raise DomainError("Ce signalement ne vise pas un avis.", field='action')
            self.reviews.hide_reviews([report.review])  # passe aussi les autres signalements de l'avis en RESOLVED
        elif action in self.PLACE_ACTIONS:
            if report.review is not None:
                raise DomainError('Ce signalement vise un avis, pas un lieu.', field='action')
            self.places.set_status([report.place_id], self.PLACE_ACTIONS[action])
            self.repository.resolve_open_for_place(report.place)
        elif action != 'none':
            raise DomainError('Action inconnue.', field='action')
        return self.repository.update(report, status=Report.Status.RESOLVED)

    def reject_open(self, reports) -> int:
        """Rejette les signalements encore ouverts parmi `reports` (action de l'admin Django)."""
        return self.repository.reject_open(reports)

    def resolve_many(self, report_ids) -> int:
        """Passe en traités les signalements encore ouverts, sans toucher à leur cible."""
        return self.repository.resolve_open(self.repository.by_ids(report_ids))

    def reject_many(self, report_ids) -> int:
        return self.repository.reject_open(self.repository.by_ids(report_ids))

    def reject(self, report: Report) -> Report:
        self._ensure_open(report)
        return self.repository.update(report, status=Report.Status.REJECTED)

    @staticmethod
    def _ensure_open(report: Report) -> None:
        if report.status != Report.Status.OPEN:
            raise DomainError('Ce signalement a déjà été traité.')
