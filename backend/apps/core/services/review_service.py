from django.conf import settings
from django.db import transaction

from apps.core.models import Review
from apps.core.repositories import ReportRepository, ReviewRepository


class ReviewLimitReached(Exception):
    pass


class ReviewService:
    def __init__(
        self,
        repository: ReviewRepository | None = None,
        report_repository: ReportRepository | None = None,
    ) -> None:
        self.repository = repository or ReviewRepository()
        self.report_repository = report_repository or ReportRepository()

    def create_review(self, *, author, place, rating: int, comment: str = '') -> Review:
        # Les avis masqués comptent aussi, sinon un avis retiré pourrait être reposté sans fin.
        limit = settings.MAX_REVIEWS_PER_PLACE
        if self.repository.count_by_author_and_place(author, place) >= limit:
            raise ReviewLimitReached(f'Tu as déjà laissé {limit} avis sur ce lieu.')
        return self.repository.create(author=author, place=place, rating=rating, comment=comment)

    @transaction.atomic
    def hide_reviews(self, reviews) -> int:
        """Masque les avis et clôt leurs signalements ouverts."""
        reviews = list(reviews)
        self.report_repository.resolve_open_for_reviews(reviews)
        return self.repository.set_status(reviews, Review.Status.HIDDEN)

    def publish_reviews(self, reviews) -> int:
        return self.repository.set_status(list(reviews), Review.Status.PUBLISHED)

    def list_published_for_place(self, place):
        return self.repository.list_published_for_place(place)
