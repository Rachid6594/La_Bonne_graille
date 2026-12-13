from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.core.models import Category, Favorite, Offer, Place, PlaceCategory, Report, Review
from apps.core.repositories import PlaceRepository
from apps.core.services import ReviewLimitReached, ReviewService


def make_place(**kwargs) -> Place:
    data = {
        'name': 'Chez Tantie',
        'latitude': Decimal('12.371400'),
        'longitude': Decimal('-1.519700'),
        'city': 'Ouagadougou',
        'status': Place.Status.PUBLISHED,
    }
    data.update(kwargs)
    return Place.objects.create(**data)


def make_category(slug: str) -> Category:
    return Category.objects.create(name=slug.title(), slug=slug, sticker='pin', color='#C45C26')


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
        self.assert_integrity_error(lambda: Report.objects.create(reporter=self.user, reason='Fermé'))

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


class PlaceApiTests(APITestCase):
    def test_list_only_returns_published_places(self):
        make_place(name='Publié')
        make_place(name='En attente', status=Place.Status.PENDING)

        response = self.client.get(reverse('core:place-list'))

        self.assertEqual([p['name'] for p in response.data], ['Publié'])

    def test_detail_hides_pending_place(self):
        place = make_place(status=Place.Status.PENDING)

        response = self.client.get(reverse('core:place-detail', args=[place.pk]))

        self.assertEqual(response.status_code, 404)

    def test_created_place_is_pending_even_if_status_sent(self):
        response = self.client.post(reverse('core:place-list'), {
            'name': 'Maquis du coin',
            'latitude': '12.360000',
            'longitude': '-1.530000',
            'city': 'Ouagadougou',
            'status': 'PUBLISHED',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], Place.Status.PENDING)
        self.assertEqual(response.data['review_count'], 0)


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

    def report(self, review, status=Report.Status.OPEN):
        return Report.objects.create(reporter=self.reporter, reason='Abusif', review=review, status=status)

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
        for _ in range(3):
            self.report(self.review)
        self.report(self.other)
        self.client.force_login(User.objects.create_superuser('admin'))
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


class PublicSiteTests(TestCase):
    def setUp(self):
        self.garba = Category.objects.create(name='Garba', slug='garba', sticker='bol', color='#2A9D8F')
        self.braise = Category.objects.create(name='Poulet braisé', slug='poulet-braise', sticker='poulet', color='#E76F51')
        self.place = make_place(
            name='Garba de Tantie Awa', district='Ouaga 2000', phone='+226 70 00 00 00',
            description='Garba frais tous les midis.',
        )
        PlaceCategory.objects.create(place=self.place, category=self.garba, is_primary=True)
        PlaceCategory.objects.create(place=self.place, category=self.braise)
        self.pending = make_place(name='Lieu en attente', status=Place.Status.PENDING)
        author = User.objects.create_user('issa')
        Review.objects.create(place=self.place, author=author, rating=4, comment='Très bon attiéké.')
        Review.objects.create(place=self.place, author=author, rating=1, comment='Avis masqué', status='HIDDEN')

    def test_home_lists_published_places_and_used_categories(self):
        Category.objects.create(name='Vide', slug='vide', sticker='x', color='#000000')

        response = self.client.get(reverse('core:home'))

        self.assertContains(response, self.place.get_absolute_url())
        self.assertNotContains(response, 'Lieu en attente')
        self.assertContains(response, 'data-category="garba"')
        self.assertNotContains(response, 'data-category="vide"')
        self.assertContains(response, 'data-lat="12.3714"')

    def test_place_page_shows_details_and_share_tags(self):
        response = self.client.get(self.place.get_absolute_url())

        self.assertContains(response, '<h1>Garba de Tantie Awa</h1>', html=True)
        self.assertContains(response, 'property="og:title" content="Garba de Tantie Awa (Ouagadougou)"')
        self.assertContains(response, 'Garba à Ouaga 2000, Ouagadougou. Noté 4,0/5 sur 1 avis.')
        self.assertContains(response, 'Très bon attiéké.')
        self.assertNotContains(response, 'Avis masqué')
        self.assertContains(response, 'href="tel:+226 70 00 00 00"')
        self.assertContains(response, 'data-lat="12.371400"')

    def test_pending_place_page_is_404(self):
        response = self.client.get(self.pending.get_absolute_url())

        self.assertEqual(response.status_code, 404)

    def test_geojson_contains_published_places_with_primary_category(self):
        response = self.client.get(reverse('core:place-geojson'))

        features = response.json()['features']
        self.assertEqual(len(features), 1)
        props = features[0]['properties']
        self.assertEqual(features[0]['geometry']['coordinates'], [-1.5197, 12.3714])
        self.assertEqual(props['color'], '#2A9D8F')
        self.assertEqual(sorted(props['categories']), ['garba', 'poulet-braise'])
        self.assertEqual((props['rating'], props['review_count']), (4.0, 1))
        self.assertEqual(props['url'], self.place.get_absolute_url())

    @override_settings(MAP_DEFAULT_MARKER_COLOR='#123456')
    def test_geojson_uses_default_color_without_category(self):
        PlaceCategory.objects.all().delete()

        props = self.client.get(reverse('core:place-geojson')).json()['features'][0]['properties']

        self.assertEqual(props['color'], '#123456')
        self.assertEqual(props['categories'], [])

    def test_sitemap_lists_only_published_places(self):
        response = self.client.get('/sitemap.xml')

        self.assertContains(response, self.place.get_absolute_url())
        self.assertNotContains(response, self.pending.get_absolute_url())

    def test_robots_points_to_sitemap(self):
        response = self.client.get('/robots.txt')

        self.assertContains(response, 'Sitemap: http://testserver/sitemap.xml')
        self.assertContains(response, 'Disallow: /admin/')
