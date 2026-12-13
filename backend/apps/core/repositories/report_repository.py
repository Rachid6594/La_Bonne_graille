from apps.core.models import Report

from .base import BaseRepository


class ReportRepository(BaseRepository[Report]):
    @property
    def model(self) -> type[Report]:
        return Report

    def open_exists(self, reporter, place=None, review=None) -> bool:
        queryset = self.model.objects.filter(reporter=reporter, status=Report.Status.OPEN)
        if review is not None:
            return queryset.filter(review=review).exists()
        return queryset.filter(place=place, review__isnull=True).exists()

    def for_review(self, review):
        return self.model.objects.filter(review=review).select_related('reporter').order_by('-created_at')

    def resolve_open_for_reviews(self, reviews) -> int:
        return self.model.objects.filter(
            review__in=[r.pk for r in reviews], status=Report.Status.OPEN,
        ).update(status=Report.Status.RESOLVED)

    def resolve_open(self, reports) -> int:
        return reports.filter(status=Report.Status.OPEN).update(status=Report.Status.RESOLVED)

    def reject_open(self, reports) -> int:
        return reports.filter(status=Report.Status.OPEN).update(status=Report.Status.REJECTED)

    def resolve_open_for_place(self, place) -> int:
        return self.model.objects.filter(
            place=place, review__isnull=True, status=Report.Status.OPEN,
        ).update(status=Report.Status.RESOLVED)

    def admin_search(self, *, status: str = '', target: str = ''):
        queryset = self.model.objects.select_related('reporter', 'place', 'review', 'review__author', 'review__place')
        if status:
            queryset = queryset.filter(status=status)
        if target == 'review':
            queryset = queryset.filter(review__isnull=False)
        elif target == 'place':
            queryset = queryset.filter(review__isnull=True)
        return queryset

    def get_with_target(self, pk) -> Report | None:
        return self.admin_search().filter(pk=pk).first()
