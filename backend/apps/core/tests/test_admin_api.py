from django.test import override_settings
from django.urls import reverse

from apps.core.models import Category, Place, Report, Review
from apps.core.tests.helpers import (
    ApiTestCase,
    TempMediaMixin,
    link,
    make_admin,
    make_category,
    make_place,
    make_user,
    upload,
)


class AdminApiTestCase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.login(make_admin())


class AdminDashboardTests(AdminApiTestCase):
    def test_counts(self):
        place = make_place()
        make_place(name='En attente', status=Place.Status.PENDING)
        review = Review.objects.create(place=place, author=make_user('a'), rating=3)
        Report.objects.create(reporter=make_user('b'), reason=Report.Reason.SPAM, review=review, place=place)

        data = self.client.get(reverse('core:admin-dashboard')).data

        self.assertEqual(data['places'], {'PENDING': 1, 'PUBLISHED': 1, 'REJECTED': 0, 'CLOSED': 0})
        self.assertEqual(data['reviews']['PUBLISHED'], 1)
        self.assertEqual(data['open_reports'], 1)
        self.assertEqual(data['users'], 3)


class AdminPlaceTests(AdminApiTestCase):
    def setUp(self):
        super().setUp()
        self.pending = make_place(name='Maquis en attente', status=Place.Status.PENDING, created_by=make_user('kader'))
        self.published = make_place(name='Maquis publié')

    def test_lists_with_status_filter_and_report_count(self):
        Report.objects.create(reporter=make_user('x'), reason=Report.Reason.CLOSED, place=self.published)

        pending = self.client.get(reverse('core:admin-place-list'), {'status': 'PENDING'}).data['results']
        everything = self.client.get(reverse('core:admin-place-list')).data['results']

        self.assertEqual([(p['name'], p['created_by']['pseudo']) for p in pending], [('Maquis en attente', 'kader')])
        counts = {p['name']: p['open_report_count'] for p in everything}
        self.assertEqual(counts, {'Maquis en attente': 0, 'Maquis publié': 1})

    def test_publishes_several_places_at_once(self):
        response = self.client.post(reverse('core:admin-place-status'), {
            'ids': [str(self.pending.pk)], 'status': 'PUBLISHED',
        })

        self.assertEqual(response.data, {'updated': 1})
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, Place.Status.PUBLISHED)

    def test_edits_any_field_including_status_and_categories(self):
        make_category('garba')
        url = reverse('core:admin-place-detail', args=[self.published.pk])

        response = self.client.patch(url, {'name': 'Corrigé', 'status': 'CLOSED', 'category_slugs': ['garba']})

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data['name'], response.data['status']), ('Corrigé', 'CLOSED'))
        self.assertEqual(response.data['primary_category']['slug'], 'garba')

    def test_deletes_a_place(self):
        response = self.client.delete(reverse('core:admin-place-detail', args=[self.pending.pk]))

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Place.objects.filter(pk=self.pending.pk).exists())


@override_settings(REVIEW_REPORTS_ALERT_THRESHOLD=2)
class AdminReviewTests(AdminApiTestCase):
    def setUp(self):
        super().setUp()
        place = make_place()
        self.reported = Review.objects.create(place=place, author=make_user('a'), rating=1, comment='Nul')
        self.quiet = Review.objects.create(place=place, author=make_user('b'), rating=5)
        for pseudo in ('c', 'd'):
            Report.objects.create(
                reporter=make_user(pseudo), reason=Report.Reason.INAPPROPRIATE, review=self.reported, place=place,
            )

    def test_heavily_reported_filter(self):
        url = reverse('core:admin-review-list')

        many = self.client.get(url, {'reported': 'many'}).data['results']
        everything = self.client.get(url).data['results']

        self.assertEqual([(r['id'], r['open_report_count']) for r in many], [(str(self.reported.pk), 2)])
        self.assertEqual(everything[0]['id'], str(self.reported.pk))  # les plus signalés en premier

    def test_hide_then_publish(self):
        hidden = self.client.post(reverse('core:admin-review-hide'), {'ids': [str(self.reported.pk)]})

        self.assertEqual(hidden.data, {'updated': 1})
        self.reported.refresh_from_db()
        self.assertEqual(self.reported.status, Review.Status.HIDDEN)
        self.assertFalse(Report.objects.filter(status=Report.Status.OPEN).exists())

        self.client.post(reverse('core:admin-review-publish'), {'ids': [str(self.reported.pk)]})
        self.reported.refresh_from_db()
        self.assertEqual(self.reported.status, Review.Status.PUBLISHED)


class AdminReportTests(AdminApiTestCase):
    def setUp(self):
        super().setUp()
        self.place = make_place()
        self.review = Review.objects.create(place=self.place, author=make_user('auteur'), rating=1)
        self.review_report = Report.objects.create(
            reporter=make_user('r1'), reason=Report.Reason.SPAM, review=self.review, place=self.place,
        )
        self.place_report = Report.objects.create(
            reporter=make_user('r2'), reason=Report.Reason.CLOSED, place=self.place,
        )

    def resolve(self, report, action):
        return self.client.post(reverse('core:admin-report-resolve', args=[report.pk]), {'action': action})

    def test_lists_open_review_reports_with_their_target(self):
        data = self.client.get(reverse('core:admin-report-list'), {'status': 'OPEN', 'target': 'review'}).data

        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['review']['author']['pseudo'], 'auteur')
        self.assertEqual(data['results'][0]['reason_label'], 'Spam ou publicité')

    def test_resolve_by_hiding_the_review(self):
        response = self.resolve(self.review_report, 'hide_review')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], 'RESOLVED')
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, Review.Status.HIDDEN)

    def test_resolve_by_closing_the_place(self):
        response = self.resolve(self.place_report, 'close_place')

        self.assertEqual(response.status_code, 200, response.data)
        self.place.refresh_from_db()
        self.assertEqual(self.place.status, Place.Status.CLOSED)
        self.review_report.refresh_from_db()
        self.assertEqual(self.review_report.status, Report.Status.OPEN)  # l'avis reste à traiter à part

    def test_action_must_match_the_target(self):
        self.assertEqual(self.resolve(self.place_report, 'hide_review').status_code, 400)
        self.assertEqual(self.resolve(self.review_report, 'close_place').status_code, 400)

    def test_reject_and_cannot_process_twice(self):
        url = reverse('core:admin-report-reject', args=[self.place_report.pk])

        self.assertEqual(self.client.post(url).data['status'], 'REJECTED')
        self.assertEqual(self.client.post(url).status_code, 400)
        self.place.refresh_from_db()
        self.assertEqual(self.place.status, Place.Status.PUBLISHED)


class AdminCategoryTests(TempMediaMixin, AdminApiTestCase):
    def test_create_update_and_upload_image(self):
        created = self.client.post(reverse('core:admin-category-list'), {
            'name': 'Garba', 'slug': 'garba', 'icon': 'poisson', 'color': '#2A9D8F', 'display_order': 1,
        })
        self.assertEqual(created.status_code, 201, created.data)
        pk = created.data['id']

        updated = self.client.patch(reverse('core:admin-category-detail', args=[pk]), {'is_active': False})
        self.assertFalse(updated.data['is_active'])

        image = self.client.post(
            reverse('core:admin-category-image', args=[pk]), {'image': upload()}, format='multipart',
        )
        self.assertEqual(image.status_code, 200, image.data)
        self.assertIn('/media/categories/', image.data['image_url'])

    def test_rejects_invalid_color(self):
        response = self.client.post(reverse('core:admin-category-list'), {
            'name': 'Garba', 'slug': 'garba', 'icon': 'poisson', 'color': 'rouge',
        })

        self.assertEqual(response.status_code, 400)

    def test_cannot_delete_a_used_category(self):
        used = make_category('garba')
        link(make_place(), used, primary=True)
        unused = make_category('alloco')

        refused = self.client.delete(reverse('core:admin-category-detail', args=[used.pk]))
        deleted = self.client.delete(reverse('core:admin-category-detail', args=[unused.pk]))

        self.assertEqual(refused.status_code, 400)
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(list(Category.objects.values_list('slug', flat=True)), ['garba'])
