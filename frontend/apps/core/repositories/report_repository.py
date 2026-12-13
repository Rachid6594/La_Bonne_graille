from apps.core.models import Report

from .base import BaseRepository


class ReportRepository(BaseRepository[Report]):
    @property
    def model(self) -> type[Report]:
        return Report

    def resolve_open_for_reviews(self, reviews) -> int:
        return self.model.objects.filter(
            review__in=[r.pk for r in reviews], status=Report.Status.OPEN,
        ).update(status=Report.Status.RESOLVED)
