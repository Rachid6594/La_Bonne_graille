from django.contrib.gis.geos import Point
from django.core.files.base import ContentFile
from django.test import override_settings
from django.urls import reverse

from apps.core.models import Favorite, Place, PlacePhoto, Report, Review
from apps.core.tests.helpers import (
    ApiTestCase,
    TempMediaMixin,
    image_bytes,
    link,
    make_admin,
    make_category,
    make_place,
    make_user,
    upload,
)

PLACE_PAYLOAD = {
    'name': 'Maquis du coin',
    'latitude': 12.36,
    'longitude': -1.53,
    'city': 'Ouagadougou',
    'category_slugs': ['garba'],
}


class CategoryApiTests(ApiTestCase):
    def test_lists_active_categories_with_published_place_count(self):
        garba = make_category('garba', display_order=1)
        make_category('alloco', display_order=0)
        make_category('cachee', is_active=False)
        link(make_place(), garba, primary=True)
        link(make_place(name='En attente', status=Place.Status.PENDING), garba)

        response = self.client.get(reverse('core:category-list'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual([(c['slug'], c['place_count']) for c in response.data], [('alloco', 0), ('garba', 1)])


    def test_deactivated_category_disappears_for_users(self):
        garba = make_category('garba')
        hidden = make_category('cachee', is_active=False)
        place = make_place()
        link(place, garba, primary=True)
        link(place, hidden)

        detail = self.client.get(reverse('core:place-detail', args=[place.pk])).data
        by_hidden = self.client.get(reverse('core:place-list'), {'category': 'cachee'}).data
        feature = self.client.get(reverse('core:place-geojson')).data['features'][0]

        self.assertEqual([c['slug'] for c in detail['categories']], ['garba'])
        self.assertEqual(by_hidden, [])
        self.assertEqual(feature['properties']['categories'], ['garba'])


class PlaceListApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.garba = make_category('garba')
        self.braise = make_category('poulet-braise', name='Poulet braisé')
        self.awa = make_place(name='Garba de Tantie Awa', district='Gounghin')
        link(self.awa, self.garba, primary=True)
        self.yaar = make_place(name='Le Braisé du Yaar', location=Point(-1.4800, 12.3900, srid=4326))
        link(self.yaar, self.braise, primary=True)
        make_place(name='En attente', status=Place.Status.PENDING)

    def get(self, **params):
        response = self.client.get(reverse('core:place-list'), params)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_page_parameter_gives_a_paginated_answer(self):
        data = self.get(page=1, page_size=1)

        self.assertEqual(data['count'], 2)
        self.assertEqual(len(data['results']), 1)
        self.assertIsNotNone(data['next'])

    def test_lists_only_published_places_as_a_plain_list(self):
        data = self.get()

        self.assertEqual({p['name'] for p in data}, {'Garba de Tantie Awa', 'Le Braisé du Yaar'})
        place = next(p for p in data if p['slug'] == self.awa.slug)
        self.assertEqual((place['latitude'], place['longitude']), (12.3714, -1.5197))
        self.assertEqual(place['primary_category']['slug'], 'garba')
        self.assertIsNone(place['distance_m'])

    def test_filters_by_category(self):
        self.assertEqual([p['slug'] for p in self.get(category='garba')], [self.awa.slug])

    def test_search_ignores_accents_and_case(self):
        self.assertEqual([p['slug'] for p in self.get(q='BRAISE')], [self.yaar.slug])
        self.assertEqual([p['slug'] for p in self.get(q='gounghin')], [self.awa.slug])

    def test_near_me_filters_by_radius_and_sorts_by_distance(self):
        # Point à environ 200 m de Tantie Awa et 4,6 km du Yaar.
        close = self.get(lat=12.3730, lng=-1.5205, radius=1000)
        self.assertEqual([p['slug'] for p in close], [self.awa.slug])
        self.assertTrue(150 < close[0]['distance_m'] < 250)

        both = self.get(lat=12.3730, lng=-1.5205, radius=10000)
        self.assertEqual([p['slug'] for p in both], [self.awa.slug, self.yaar.slug])

    def test_near_me_needs_both_coordinates(self):
        response = self.client.get(reverse('core:place-list'), {'lat': '12.3'})

        self.assertEqual(response.status_code, 400)

    def test_geojson_can_be_limited_to_the_visible_area(self):
        url = reverse('core:place-geojson')

        everything = self.client.get(url).json()['features']
        visible = self.client.get(url, {'bbox': '-1.53,12.36,-1.51,12.38'}).json()['features']

        self.assertEqual(len(everything), 2)
        self.assertEqual([f['properties']['slug'] for f in visible], [self.awa.slug])
        self.assertEqual(self.client.get(url, {'bbox': 'n,i,m,p'}).status_code, 400)


class PlaceDetailApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user('owner')
        self.place = make_place(created_by=self.owner)
        self.pending = make_place(name='En attente', status=Place.Status.PENDING, created_by=self.owner)

    def url(self, place):
        return reverse('core:place-detail', args=[place.pk])

    def test_published_place_has_share_link(self):
        data = self.client.get(self.url(self.place)).data

        self.assertEqual(data['web_url'], f'http://testserver/lieux/{self.place.slug}/')
        self.assertFalse(data['is_favorite'])
        self.assertFalse(data['can_edit'])

    def test_pending_place_is_hidden_except_for_its_creator(self):
        self.assertEqual(self.client.get(self.url(self.pending)).status_code, 404)
        self.login(make_user('other'))
        self.assertEqual(self.client.get(self.url(self.pending)).status_code, 404)

        self.login(self.owner)
        data = self.client.get(self.url(self.pending)).data
        self.assertEqual(data['status'], Place.Status.PENDING)
        self.assertIsNone(data['web_url'])
        self.assertTrue(data['can_edit'])

    def test_is_favorite_reflects_the_connected_user(self):
        user = self.login(make_user('fan'))
        Favorite.objects.create(user=user, place=self.place)

        self.assertTrue(self.client.get(self.url(self.place)).data['is_favorite'])


class PlaceWriteApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        make_category('garba')
        make_category('alloco')
        self.user = make_user('kader')

    def test_anonymous_cannot_propose_a_place(self):
        response = self.client.post(reverse('core:place-list'), PLACE_PAYLOAD)

        self.assertEqual(response.status_code, 401)

    def test_created_place_is_pending_with_its_categories(self):
        self.login(self.user)

        response = self.client.post(reverse('core:place-list'), {
            **PLACE_PAYLOAD, 'status': 'PUBLISHED',
            'category_slugs': ['garba', 'alloco'], 'primary_category': 'alloco',
        })

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['status'], Place.Status.PENDING)
        self.assertEqual(response.data['primary_category']['slug'], 'alloco')
        self.assertEqual([c['slug'] for c in response.data['categories']], ['alloco', 'garba'])
        place = Place.objects.get(pk=response.data['id'])
        self.assertEqual(place.created_by, self.user)
        self.assertEqual((place.latitude, place.longitude), (12.36, -1.53))

    def test_rejects_unknown_category_and_point_outside_burkina(self):
        self.login(self.user)
        url = reverse('core:place-list')

        unknown = self.client.post(url, {**PLACE_PAYLOAD, 'category_slugs': ['pizza']})
        swapped = self.client.post(url, {**PLACE_PAYLOAD, 'latitude': -1.53, 'longitude': 12.36})

        self.assertEqual(unknown.status_code, 400)
        self.assertIn('category_slugs', unknown.data)
        self.assertEqual(swapped.status_code, 400)
        self.assertIn('latitude', swapped.data)
        self.assertFalse(Place.objects.exists())

    def test_creator_edits_while_pending_only(self):
        self.login(self.user)
        place_id = self.client.post(reverse('core:place-list'), PLACE_PAYLOAD).data['id']
        url = reverse('core:place-detail', args=[place_id])

        response = self.client.patch(url, {'name': 'Maquis renommé', 'latitude': 12.37, 'longitude': -1.52})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data['name'], response.data['latitude']), ('Maquis renommé', 12.37))
        self.assertEqual(self.client.patch(url, {'latitude': 12.4}).status_code, 400)

        Place.objects.filter(pk=place_id).update(status=Place.Status.PUBLISHED)
        self.assertEqual(self.client.patch(url, {'name': 'Encore'}).status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)

    def test_other_user_cannot_edit(self):
        place = make_place(created_by=self.user, status=Place.Status.PENDING)
        self.login(make_user('intrus'))

        response = self.client.patch(reverse('core:place-detail', args=[place.pk]), {'name': 'Pirate'})

        self.assertEqual(response.status_code, 404)

    def test_my_places_include_pending_ones(self):
        make_place(name='À moi', created_by=self.user, status=Place.Status.PENDING)
        make_place(name='Pas à moi')
        self.login(self.user)

        response = self.client.get(reverse('core:my-places'))

        self.assertEqual([(p['name'], p['status']) for p in response.data['results']], [('À moi', 'PENDING')])



class CategoryImageApiTests(TempMediaMixin, ApiTestCase):
    """L'image de l'accueil d'une catégorie suit chaque lieu, pour l'appli."""

    def test_place_carries_its_category_image(self):
        porc = make_category('porc')
        porc.image.save('porc.jpg', ContentFile(image_bytes()), save=True)
        place = make_place()
        link(place, porc, primary=True)

        listed = self.client.get(reverse('core:place-list')).data[0]['primary_category']
        detail = self.client.get(reverse('core:place-detail', args=[place.pk])).data

        self.assertTrue(listed['image_url'].startswith('http://testserver/media/categories/'))
        self.assertEqual(detail['categories'][0]['image_url'], listed['image_url'])

    def test_no_image_gives_null(self):
        place = make_place()
        link(place, make_category('garba'), primary=True)

        listed = self.client.get(reverse('core:place-list')).data[0]['primary_category']

        self.assertIsNone(listed['image_url'])

class PlacePhotoApiTests(TempMediaMixin, ApiTestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user('owner')
        self.place = make_place(created_by=self.owner)
        self.url = reverse('core:place-photo-list', args=[self.place.pk])

    def test_creator_uploads_and_deletes_a_photo(self):
        self.login(self.owner)

        response = self.client.post(self.url, {'image': upload()}, format='multipart')

        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data['image_url'].startswith('http://testserver/media/places/'))
        photo = PlacePhoto.objects.get()
        self.assertTrue(photo.image.storage.exists(photo.image.name))

        detail = self.client.get(reverse('core:place-detail', args=[self.place.pk])).data
        self.assertEqual(detail['cover_url'], response.data['image_url'])

        # Le fichier est supprimé après la validation de la transaction (apps/core/signals.py).
        with self.captureOnCommitCallbacks(execute=True):
            deleted = self.client.delete(reverse('core:place-photo-detail', args=[self.place.pk, photo.pk]))
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(photo.image.storage.exists(photo.image.name))

    def test_other_user_cannot_add_photos(self):
        self.login(make_user('intrus'))

        response = self.client.post(self.url, {'image': upload()}, format='multipart')

        self.assertEqual(response.status_code, 403)

    def test_rejects_a_file_that_is_not_an_image(self):
        self.login(self.owner)

        response = self.client.post(
            self.url, {'image': upload('menu.jpg', b'pas une image', 'image/jpeg')}, format='multipart',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(PlacePhoto.objects.exists())

    @override_settings(MAX_PHOTOS_PER_PLACE=1)
    def test_photo_limit(self):
        self.login(self.owner)
        self.client.post(self.url, {'image': upload()}, format='multipart')

        response = self.client.post(self.url, {'image': upload(content=image_bytes('PNG'))}, format='multipart')

        self.assertEqual(response.status_code, 400)
        self.assertEqual(PlacePhoto.objects.count(), 1)


@override_settings(MAX_REVIEWS_PER_PLACE=3)
class ReviewApiTests(TempMediaMixin, ApiTestCase):
    def setUp(self):
        super().setUp()
        self.place = make_place()
        self.author = make_user('issa')
        self.url = reverse('core:place-review-list', args=[self.place.pk])

    def test_lists_published_reviews_with_pagination(self):
        Review.objects.create(place=self.place, author=self.author, rating=4, comment='Bon')
        Review.objects.create(place=self.place, author=self.author, rating=1, status=Review.Status.HIDDEN)

        data = self.client.get(self.url).data

        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['author']['pseudo'], 'issa')
        self.assertFalse(data['results'][0]['is_mine'])

    def test_posts_up_to_the_limit(self):
        self.login(self.author)
        for rating in (5, 4, 3):
            self.assertEqual(self.client.post(self.url, {'rating': rating}).status_code, 201)

        response = self.client.post(self.url, {'rating': 2, 'comment': 'Encore'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('3 avis', response.data['detail'])

    def test_rating_must_be_between_1_and_5(self):
        self.login(self.author)

        self.assertEqual(self.client.post(self.url, {'rating': 6}).status_code, 400)

    def test_cannot_review_a_pending_place(self):
        pending = make_place(name='En attente', status=Place.Status.PENDING)
        self.login(self.author)

        response = self.client.post(reverse('core:place-review-list', args=[pending.pk]), {'rating': 5})

        self.assertEqual(response.status_code, 404)

    def test_author_edits_and_deletes_own_review_only(self):
        review = Review.objects.create(place=self.place, author=self.author, rating=2)
        url = reverse('core:review-detail', args=[review.pk])

        self.login(make_user('autre'))
        self.assertEqual(self.client.patch(url, {'rating': 1}).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

        self.login(self.author)
        response = self.client.patch(url, {'rating': 4, 'comment': 'Finalement bien'})
        self.assertEqual((response.status_code, response.data['rating']), (200, 4))
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(Review.objects.exists())

    def test_author_adds_a_photo_to_a_review(self):
        review = Review.objects.create(place=self.place, author=self.author, rating=5)
        self.login(self.author)

        response = self.client.post(
            reverse('core:review-photo-list', args=[review.pk]), {'image': upload()}, format='multipart',
        )

        self.assertEqual(response.status_code, 201, response.data)
        reviews = self.client.get(self.url).data['results']
        self.assertEqual(len(reviews[0]['photos']), 1)
        self.assertTrue(reviews[0]['is_mine'])

    def test_my_reviews_include_hidden_ones(self):
        Review.objects.create(place=self.place, author=self.author, rating=1, status=Review.Status.HIDDEN)
        self.login(self.author)

        results = self.client.get(reverse('core:my-reviews')).data['results']

        self.assertEqual([(r['status'], r['place']['slug']) for r in results], [('HIDDEN', self.place.slug)])


class FavoriteApiTests(ApiTestCase):
    def test_add_and_remove_are_idempotent(self):
        place = make_place()
        user = self.login(make_user())
        url = reverse('core:place-favorite', args=[place.pk])

        self.assertEqual(self.client.put(url).status_code, 204)
        self.assertEqual(self.client.put(url).status_code, 204)
        favorites = self.client.get(reverse('core:my-favorites')).data
        self.assertEqual([p['slug'] for p in favorites['results']], [place.slug])

        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(Favorite.objects.filter(user=user).exists())

    def test_cannot_favorite_a_pending_place(self):
        place = make_place(status=Place.Status.PENDING)
        self.login(make_user())

        self.assertEqual(self.client.put(reverse('core:place-favorite', args=[place.pk])).status_code, 404)


class ReportApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.place = make_place()
        self.review = Review.objects.create(place=self.place, author=make_user('auteur'), rating=1)
        self.user = self.login(make_user('vigilant'))
        self.url = reverse('core:report-create')

    def test_reports_a_place(self):
        response = self.client.post(self.url, {'place': self.place.pk, 'reason': 'CLOSED', 'details': 'Fermé depuis mars'})

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['reason_label'], 'Lieu fermé')
        self.assertEqual(Report.objects.get().reporter, self.user)

    def test_reports_a_review_once(self):
        first = self.client.post(self.url, {'review': self.review.pk, 'reason': 'SPAM'})
        second = self.client.post(self.url, {'review': self.review.pk, 'reason': 'INAPPROPRIATE'})

        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.data['place'], self.place.pk)
        self.assertEqual(second.status_code, 400)

    def test_needs_exactly_one_target_and_a_known_reason(self):
        both = self.client.post(self.url, {'place': self.place.pk, 'review': self.review.pk, 'reason': 'SPAM'})
        none = self.client.post(self.url, {'reason': 'SPAM'})
        bad_reason = self.client.post(self.url, {'place': self.place.pk, 'reason': 'BOF'})

        self.assertEqual([both.status_code, none.status_code, bad_reason.status_code], [400, 400, 400])

    def test_cannot_report_own_review(self):
        own = Review.objects.create(place=self.place, author=self.user, rating=5)

        response = self.client.post(self.url, {'review': own.pk, 'reason': 'SPAM'})

        self.assertEqual(response.status_code, 400)


class PermissionDefaultsTests(ApiTestCase):
    def test_admin_api_is_closed_to_users_and_anonymous(self):
        url = reverse('core:admin-dashboard')

        self.assertEqual(self.client.get(url).status_code, 401)
        self.login(make_user())
        self.assertEqual(self.client.get(url).status_code, 403)
        self.login(make_admin())
        self.assertEqual(self.client.get(url).status_code, 200)
