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

        self.assertEqual(data['places'], {'PENDING': 1, 'PUBLISHED': 1, 'HIDDEN': 0, 'REJECTED': 0, 'CLOSED': 0})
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

    def test_hidden_place_leaves_the_public_side(self):
        url = reverse('core:admin-place-detail', args=[self.published.pk])

        response = self.client.patch(url, {'status': 'HIDDEN'})

        self.assertEqual(response.data['status'], 'HIDDEN')
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(reverse('core:place-detail', args=[self.published.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('core:place-list')).data, [])
        self.assertEqual(self.client.get(reverse('core:place-page', args=[self.published.slug])).status_code, 404)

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

    def test_detail_lists_reports_even_when_there_are_none(self):
        reported = self.client.get(reverse('core:admin-review-detail', args=[self.reported.pk]))
        quiet = self.client.get(reverse('core:admin-review-detail', args=[self.quiet.pk]))

        self.assertEqual(reported.status_code, 200, reported.data)
        self.assertEqual(reported.data['comment'], 'Nul')
        self.assertEqual(reported.data['open_report_count'], 2)
        self.assertEqual(sorted(r['reporter']['pseudo'] for r in reported.data['reports']), ['c', 'd'])
        self.assertEqual(reported.data['reports'][0]['reason_label'], 'Contenu inapproprié')
        self.assertEqual((quiet.data['reports'], quiet.data['status']), ([], 'PUBLISHED'))

    def test_detail_is_for_admins_only(self):
        url = reverse('core:admin-review-detail', args=[self.quiet.pk])
        self.assertEqual(self.client.get(reverse('core:admin-review-detail', args=[self.quiet.place.pk])).status_code, 404)

        self.login(make_user('curieux'))
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_hides_a_review_nobody_reported(self):
        response = self.client.post(reverse('core:admin-review-hide'), {'ids': [str(self.quiet.pk)]})

        self.assertEqual(response.data, {'updated': 1})
        self.quiet.refresh_from_db()
        self.assertEqual(self.quiet.status, Review.Status.HIDDEN)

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

    def test_resolve_by_hiding_the_place(self):
        response = self.resolve(self.place_report, 'hide_place')

        self.assertEqual(response.status_code, 200, response.data)
        self.place.refresh_from_db()
        self.assertEqual(self.place.status, Place.Status.HIDDEN)
        self.review_report.refresh_from_db()
        self.assertEqual(self.review_report.status, Report.Status.OPEN)

    def test_action_must_match_the_target(self):
        self.assertEqual(self.resolve(self.place_report, 'hide_review').status_code, 400)
        self.assertEqual(self.resolve(self.review_report, 'close_place').status_code, 400)
        self.assertEqual(self.resolve(self.review_report, 'hide_place').status_code, 400)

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

    def test_rating_theme(self):
        created = self.client.post(reverse('core:admin-category-list'), {
            'name': 'Garba', 'slug': 'garba', 'icon': 'poisson', 'color': '#2A9D8F', 'rating_unit': 'thon',
            'rating_criteria': ['Thon', 'Prix'], 'rating_verdicts': ['1', '2', '3', '4', '5'],
        })
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data['rating_criteria'], ['Thon', 'Prix'])

        refused = self.client.patch(
            reverse('core:admin-category-detail', args=[created.data['id']]),
            {'rating_unit': 'x' * 41, 'rating_verdicts': ['Bof']},
        )
        self.assertEqual(refused.status_code, 400)
        self.assertEqual(set(refused.data), {'rating_unit', 'rating_verdicts'})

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


class AdminBulkActionTests(AdminApiTestCase):
    def setUp(self):
        super().setUp()
        self.garba = make_category('garba')
        self.unused = make_category('vide', name='Vide')
        self.first = make_place(name='Premier')
        self.second = make_place(name='Second')
        link(self.first, self.garba, primary=True)
        self.review = Review.objects.create(place=self.first, author=make_user('a'), rating=2)
        self.report = Report.objects.create(
            reporter=make_user('b'), reason=Report.Reason.SPAM, review=self.review, place=self.first,
        )

    def post(self, name, **data):
        return self.client.post(reverse(f'core:{name}'), data, format='json')

    def test_deletes_several_places_with_their_reviews(self):
        response = self.post('admin-place-delete', ids=[str(self.first.pk), str(self.second.pk)])

        self.assertEqual(response.data, {'deleted': 2})
        self.assertFalse(Review.objects.exists())
        self.assertFalse(Report.objects.exists())

    def test_deletes_several_reviews(self):
        response = self.post('admin-review-delete', ids=[str(self.review.pk)])

        self.assertEqual(response.data, {'deleted': 1})
        self.assertFalse(Report.objects.exists())
        self.assertTrue(Place.objects.filter(pk=self.first.pk).exists())

    def test_hides_then_shows_several_categories(self):
        ids = [str(self.garba.pk), str(self.unused.pk)]

        self.assertEqual(self.post('admin-category-visibility', ids=ids, is_active=False).data, {'updated': 2})
        self.assertFalse(Category.objects.filter(is_active=True).exists())
        self.post('admin-category-visibility', ids=ids, is_active=True)
        self.assertEqual(Category.objects.filter(is_active=True).count(), 2)

    def test_category_delete_keeps_the_ones_in_use(self):
        response = self.post('admin-category-delete', ids=[str(self.garba.pk), str(self.unused.pk)])

        self.assertEqual(response.data, {'deleted': 1, 'kept': ['Garba']})
        self.assertEqual(list(Category.objects.values_list('slug', flat=True)), ['garba'])

    def test_resolves_or_rejects_open_reports_only(self):
        ids = [str(self.report.pk)]

        self.assertEqual(self.post('admin-report-bulk-resolve', ids=ids).data, {'updated': 1})
        self.assertEqual(self.post('admin-report-bulk-reject', ids=ids).data, {'updated': 0})
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, Report.Status.RESOLVED)
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, Review.Status.PUBLISHED)  # sans sanction

    def test_bulk_actions_need_ids_and_an_admin(self):
        self.assertEqual(self.post('admin-place-delete', ids=[]).status_code, 400)

        self.login(make_user('curieux'))
        self.assertEqual(self.post('admin-review-delete', ids=[str(self.review.pk)]).status_code, 403)
        self.assertTrue(Review.objects.exists())
