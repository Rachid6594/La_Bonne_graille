from django.db.models import Count, Q

from apps.core.models import Report, Review

from .base import BaseRepository


class ReviewRepository(BaseRepository[Review]):
    @property
    def model(self) -> type[Review]:
        return Review

    def count_by_author_and_place(self, author, place) -> int:
        return self.model.objects.filter(author=author, place=place).count()

    def with_open_report_count(self, queryset=None):
        queryset = self.model.objects.all() if queryset is None else queryset
        return queryset.annotate(
            open_report_count=Count('reports', filter=Q(reports__status=Report.Status.OPEN)),
        )

    def list_published_for_place(self, place):
        return (
            self.model.objects.filter(place=place, status=Review.Status.PUBLISHED)
            .select_related('author')
            .prefetch_related('photos')
        )

    def set_status(self, reviews, status: str) -> int:
        return self.model.objects.filter(pk__in=[r.pk for r in reviews]).update(status=status)
