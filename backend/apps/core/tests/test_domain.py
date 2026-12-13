from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.core.models import Favorite, Offer, Place, PlaceCategory, Report, Review
from apps.core.repositories import PlaceRepository
from apps.core.services import ReviewLimitReached, ReviewService
from apps.core.tests.helpers import make_category, make_place, make_user


class ConstraintTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('kouame')
        self.place = make_place()

    def assert_integrity_error(self, create):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create()

    def test_one_primary_category_per_place(self):
        PlaceCategory.objects.create(place=self.place, category=make_category('garba'), is_primary=True)
        self.assert_integrity_error(lambda: PlaceCategory.objects.create(
            place=self.place, category=make_category('alloco'), is_primary=True,
        ))

    def test_several_secondary_categories_allowed(self):
        PlaceCategory.objects.create(place=self.place, category=make_category('garba'))
        PlaceCategory.objects.create(place=self.place, category=make_category('alloco'))
        self.assertEqual(self.place.categories.count(), 2)

    def test_rating_must_be_between_1_and_5(self):
        self.assert_integrity_error(lambda: Review.objects.create(place=self.place, author=self.user, rating=6))

    def test_price_level_must_be_between_1_and_3(self):
        self.assert_integrity_error(lambda: make_place(price_level=4))

    def test_favorite_is_unique(self):
        Favorite.objects.create(user=self.user, place=self.place)
        self.assert_integrity_error(lambda: Favorite.objects.create(user=self.user, place=self.place))

    def test_report_needs_a_target(self):
        self.assert_integrity_error(lambda: Report.objects.create(reporter=self.user, reason=Report.Reason.CLOSED))

    def test_one_open_report_per_person_and_target(self):
        review = Review.objects.create(place=self.place, author=make_user('yao'), rating=2)
        Report.objects.create(reporter=self.user, reason=Report.Reason.CLOSED, place=self.place)
        Report.objects.create(reporter=self.user, reason=Report.Reason.SPAM, review=review, place=self.place)
        self.assert_integrity_error(lambda: Report.objects.create(
            reporter=self.user, reason=Report.Reason.OTHER, place=self.place,
        ))
        self.assert_integrity_error(lambda: Report.objects.create(
            reporter=self.user, reason=Report.Reason.OTHER, review=review,
        ))

    def test_closed_report_does_not_block_a_new_one(self):
        Report.objects.create(
            reporter=self.user, reason=Report.Reason.CLOSED, place=self.place, status=Report.Status.REJECTED,
        )
        Report.objects.create(reporter=self.user, reason=Report.Reason.CLOSED, place=self.place)

        self.assertEqual(Report.objects.count(), 2)

    def test_offer_must_end_after_start(self):
        now = timezone.now()
        self.assert_integrity_error(lambda: Offer.objects.create(
            place=self.place, title='-25 % sur le menu', starts_at=now, ends_at=now - timedelta(days=1),
        ))


class PlaceRepositoryTests(TestCase):
    def test_stats_only_count_published_reviews(self):
        place = make_place()
        for pseudo, rating, status in [('a', 4, 'PUBLISHED'), ('b', 2, 'PUBLISHED'), ('c', 1, 'HIDDEN')]:
            Review.objects.create(
                place=place, author=User.objects.create_user(pseudo), rating=rating, status=status,
            )

        result = PlaceRepository().get_published(place.pk)

        self.assertEqual(result.review_count, 2)
        self.assertEqual(result.average_rating, 3)


@override_settings(MAX_REVIEWS_PER_PLACE=3)
class ReviewLimitTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('kouame')
        self.place = make_place()
        self.service = ReviewService()

    def test_fourth_review_on_same_place_is_refused(self):
        for _ in range(3):
            self.service.create_review(author=self.user, place=self.place, rating=4)

        with self.assertRaises(ReviewLimitReached):
            self.service.create_review(author=self.user, place=self.place, rating=5)

    def test_hidden_reviews_count_in_the_limit(self):
        for _ in range(3):
            self.service.create_review(author=self.user, place=self.place, rating=4)
        self.service.hide_reviews(Review.objects.all())

        with self.assertRaises(ReviewLimitReached):
            self.service.create_review(author=self.user, place=self.place, rating=5)

    def test_limit_is_per_place(self):
        for _ in range(3):
            self.service.create_review(author=self.user, place=self.place, rating=4)

        self.service.create_review(author=self.user, place=make_place(name='Autre'), rating=4)


class ReviewModerationTests(TestCase):
    def setUp(self):
        self.place = make_place()
        self.review = Review.objects.create(place=self.place, author=User.objects.create_user('a'), rating=1)
        self.other = Review.objects.create(place=self.place, author=User.objects.create_user('b'), rating=5)
        self.reporter = User.objects.create_user('c')

    def report(self, review, status=Report.Status.OPEN, reporter=None):
        return Report.objects.create(
            reporter=reporter or self.reporter, reason=Report.Reason.INAPPROPRIATE, review=review, status=status,
        )

    def test_hiding_resolves_only_open_reports_of_hidden_reviews(self):
        open_report = self.report(self.review)
        rejected_report = self.report(self.review, Report.Status.REJECTED)
        other_report = self.report(self.other)

        ReviewService().hide_reviews([self.review])

        self.review.refresh_from_db()
        self.assertEqual(self.review.status, Review.Status.HIDDEN)
        statuses = {r.pk: r.status for r in Report.objects.all()}
        self.assertEqual(statuses[open_report.pk], Report.Status.RESOLVED)
        self.assertEqual(statuses[rejected_report.pk], Report.Status.REJECTED)
        self.assertEqual(statuses[other_report.pk], Report.Status.OPEN)

    def test_hidden_review_leaves_place_stats(self):
        ReviewService().hide_reviews([self.review])

        place = PlaceRepository().get_published(self.place.pk)
        self.assertEqual((place.review_count, place.average_rating), (1, 5))

    @override_settings(REVIEW_REPORTS_ALERT_THRESHOLD=3)
    def test_admin_lists_heavily_reported_reviews_and_hides_them(self):
        for pseudo in ('d', 'e', 'f'):
            self.report(self.review, reporter=User.objects.create_user(pseudo))
        self.report(self.other)
        self.client.force_login(User.objects.create_superuser('admin', 'admin@example.com'))
        url = reverse('admin:core_review_changelist')

        listing = self.client.get(url, {'reported': 'many'})
        self.assertEqual(list(listing.context['cl'].queryset), [self.review])

        self.client.post(url, {'action': 'hide', '_selected_action': [self.review.pk]})
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, Review.Status.HIDDEN)


class PlaceSlugTests(TestCase):
    def test_slug_is_generated_and_unique(self):
        first = make_place(name='Maquis Le Verdoyant')
        second = make_place(name='Maquis Le Verdoyant')

        self.assertEqual(first.slug, 'maquis-le-verdoyant')
        self.assertEqual(second.slug, 'maquis-le-verdoyant-2')
        self.assertEqual(first.get_absolute_url(), '/lieux/maquis-le-verdoyant/')

    def test_existing_slug_is_kept_when_name_changes(self):
        place = make_place(name='Chez Awa')
        place.name = 'Chez Awa et fils'
        place.save()

        self.assertEqual(place.slug, 'chez-awa')
