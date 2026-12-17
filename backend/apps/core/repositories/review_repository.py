from django.db.models import Count, Q

from apps.core.models import Place, Report, Review, ReviewPhoto

from .base import BaseRepository


class ReviewRepository(BaseRepository[Review]):
    @property
    def model(self) -> type[Review]:
        return Review

    def lock_author(self, author) -> None:
        """Verrouille la ligne de l'auteur jusqu'à la fin de la transaction."""
        type(author).objects.select_for_update().filter(pk=author.pk).first()

    def targeted_by(self, reports):
        return self.model.objects.filter(reports__in=reports).distinct()

    def count_by_author_and_place(self, author, place) -> int:
        return self.model.objects.filter(author=author, place=place).count()

    def with_open_report_count(self, queryset=None):
        queryset = self.model.objects.all() if queryset is None else queryset
        return queryset.annotate(
            open_report_count=Count('reports', filter=Q(reports__status=Report.Status.OPEN)),
        )

    def _with_relations(self, queryset):
        return queryset.select_related('author', 'place').prefetch_related('photos')

    def list_published_for_place(self, place):
        return self._with_relations(self.model.objects.filter(place=place, status=Review.Status.PUBLISHED))

    def latest_published_by_authors(self, author_ids) -> dict:
        """Dernier avis publié de chaque auteur, sur un lieu visible de tous : {auteur: avis}."""
        reviews = (
            self.model.objects.filter(
                author_id__in=author_ids, status=Review.Status.PUBLISHED, place__status=Place.Status.PUBLISHED,
            )
            .select_related('place')
            .order_by('author_id', '-created_at')
            .distinct('author_id')
        )
        return {review.author_id: review for review in reviews}

    def list_by_author(self, author):
        return self._with_relations(self.model.objects.filter(author=author))

    def get_published(self, pk) -> Review | None:
        return self._with_relations(self.model.objects.filter(pk=pk, status=Review.Status.PUBLISHED)).first()

    def get_by_author(self, pk, author) -> Review | None:
        return self._with_relations(self.model.objects.filter(pk=pk, author=author)).first()

    def admin_search(self, *, status: str = '', reported_min: int = 0, query: str = '', place_id=None):
        queryset = self.model.objects.all()
        if status:
            queryset = queryset.filter(status=status)
        if query:
            queryset = queryset.filter(
                Q(comment__icontains=query) | Q(author__pseudo__icontains=query) | Q(place__name__icontains=query)
            )
        if place_id:
            queryset = queryset.filter(place_id=place_id)
        queryset = self.with_open_report_count(self._with_relations(queryset))
        if reported_min:
            queryset = queryset.filter(open_report_count__gte=reported_min)
        return queryset.order_by('-open_report_count', '-created_at')

    def set_status(self, reviews, status: str) -> int:
        return self.model.objects.filter(pk__in=[r.pk for r in reviews]).update(status=status)

    def count_photos(self, review) -> int:
        return ReviewPhoto.objects.filter(review=review).count()

    def create_photo(self, review, content, order: int) -> ReviewPhoto:
        photo = ReviewPhoto(review=review, order=order)
        photo.image.save(content.name, content, save=False)
        photo.save()
        return photo

    def get_photo(self, review, photo_id) -> ReviewPhoto | None:
        return ReviewPhoto.objects.filter(review=review, pk=photo_id).first()
