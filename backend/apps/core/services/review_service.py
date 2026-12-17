from django.conf import settings
from django.db import transaction

from apps.core.exceptions import DomainError
from apps.core.images import process_image
from apps.core.models import Review
from apps.core.repositories import ReportRepository, ReviewRepository


class ReviewLimitReached(DomainError):
    pass


class ReviewService:
    def __init__(
        self,
        repository: ReviewRepository | None = None,
        report_repository: ReportRepository | None = None,
    ) -> None:
        self.repository = repository or ReviewRepository()
        self.report_repository = report_repository or ReportRepository()

    # Lecture

    def list_published_for_place(self, place, viewer=None):
        return self.repository.list_published_for_place(place, viewer)

    def list_by_author(self, author):
        return self.repository.list_by_author(author)

    def get_published(self, review_id, viewer=None):
        return self.repository.get_published(review_id, viewer)

    def get_by_author(self, review_id, author):
        return self.repository.get_by_author(review_id, author)

    def admin_search(self, *, status: str = '', reported: str = '', query: str = '', place_id=None):
        reported_min = {'any': 1, 'many': settings.REVIEW_REPORTS_ALERT_THRESHOLD}.get(reported, 0)
        return self.repository.admin_search(status=status, reported_min=reported_min, query=query, place_id=place_id)

    # Écriture

    @transaction.atomic
    def create_review(self, *, author, place, rating: int, comment: str = '', criteria: dict | None = None) -> Review:
        # Verrou sur l'auteur : deux envois simultanés ne peuvent pas dépasser la limite ensemble.
        self.repository.lock_author(author)
        # Les avis masqués comptent aussi, sinon un avis retiré pourrait être reposté sans fin.
        limit = settings.MAX_REVIEWS_PER_PLACE
        if self.repository.count_by_author_and_place(author, place) >= limit:
            raise ReviewLimitReached(f'Tu as déjà laissé {limit} avis sur ce lieu.')
        return self.repository.create(
            author=author, place=place, rating=rating, comment=comment, criteria=criteria or {},
        )

    def update_review(self, review: Review, **data) -> Review:
        return self.repository.update(review, **data)

    def set_hungry(self, user, review: Review, hungry: bool) -> int:
        """« J'ai faim » (ou plus faim) sur un avis. Renvoie le nouveau total."""
        self.repository.set_hungry(user, review, hungry)
        return self.repository.count_hungry(review)

    def delete_review(self, review: Review) -> None:
        self.repository.delete(review)

    def delete_reviews(self, review_ids) -> int:
        """Suppression définitive, avec photos et signalements."""
        return self.repository.delete_many(review_ids)

    def add_photo(self, review: Review, uploaded):
        count = self.repository.count_photos(review)
        if count >= settings.MAX_PHOTOS_PER_REVIEW:
            raise DomainError(f'{settings.MAX_PHOTOS_PER_REVIEW} photos maximum par avis.')
        return self.repository.create_photo(review, process_image(uploaded), order=count)

    def get_photo(self, review: Review, photo_id):
        return self.repository.get_photo(review, photo_id)

    @staticmethod
    def delete_photo(photo) -> None:
        photo.delete()  # le fichier est supprimé par apps/core/signals.py

    # Modération

    @transaction.atomic
    def hide_reviews(self, reviews) -> int:
        """Masque les avis et clôt leurs signalements ouverts."""
        reviews = list(reviews)
        self.report_repository.resolve_open_for_reviews(reviews)
        return self.repository.set_status(reviews, Review.Status.HIDDEN)

    def hide_reported(self, reports) -> int:
        """Masque les avis visés par ces signalements (action de l'admin Django)."""
        return self.hide_reviews(self.repository.targeted_by(reports))

    def publish_reviews(self, reviews) -> int:
        return self.repository.set_status(list(reviews), Review.Status.PUBLISHED)
