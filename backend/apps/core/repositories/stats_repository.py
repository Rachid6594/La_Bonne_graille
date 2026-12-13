from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count
from django.utils import timezone

from apps.core.models import Place, Report, Review


class StatsRepository:
    """Chiffres du tableau de bord du backoffice."""

    def dashboard(self) -> dict:
        week_ago = timezone.now() - timedelta(days=7)
        places = dict(Place.objects.values_list('status').annotate(total=Count('pk')).order_by())
        reviews = dict(Review.objects.values_list('status').annotate(total=Count('pk')).order_by())
        users = get_user_model().objects
        return {
            'places': {status: places.get(status, 0) for status in Place.Status.values},
            'reviews': {status: reviews.get(status, 0) for status in Review.Status.values},
            'open_reports': Report.objects.filter(status=Report.Status.OPEN).count(),
            'users': users.count(),
            'new_users_7d': users.filter(created_at__gte=week_ago).count(),
            'new_places_7d': Place.objects.filter(created_at__gte=week_ago).count(),
            'new_reviews_7d': Review.objects.filter(created_at__gte=week_ago).count(),
        }
