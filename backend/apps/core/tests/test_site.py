from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import Category, Place, PlaceCategory, Review
from apps.core.services import PlaceService
from apps.core.tests.helpers import TempMediaMixin, make_place, upload


class PublicSiteTests(TestCase):
    def setUp(self):
        self.garba = Category.objects.create(name='Garba', slug='garba', icon='poisson', color='#2A9D8F')
        self.braise = Category.objects.create(name='Poulet braisé', slug='poulet-braise', icon='poulet', color='#E76F51')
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
        Category.objects.create(name='Vide', slug='vide', icon='plat', color='#000000')

        response = self.client.get(reverse('core:home'))

        self.assertContains(response, self.place.get_absolute_url())
        self.assertNotContains(response, 'Lieu en attente')
        self.assertContains(response, 'data-category="garba"')
        self.assertNotContains(response, 'data-category="vide"')
        self.assertContains(response, 'data-lat="12.3714"')

    @mock.patch('apps.core.views.HOME_PLACES_PER_PAGE', 1)
    def test_home_list_is_paginated(self):
        make_place(name='Deuxième lieu')

        first = self.client.get(reverse('core:home'))
        second = self.client.get(reverse('core:home'), {'page': 2})

        self.assertContains(first, 'Page 1 sur 2')
        self.assertContains(first, 'rel="next"')
        self.assertContains(second, 'Page 2 sur 2')
        self.assertContains(second, 'rel="prev"')

    def test_place_page_shows_details_and_share_tags(self):
        response = self.client.get(self.place.get_absolute_url())

        self.assertContains(response, '<h1>Garba de Tantie Awa</h1>', html=True)
        self.assertContains(response, 'property="og:title" content="Garba de Tantie Awa (Ouagadougou)"')
        self.assertContains(response, 'Garba à Ouaga 2000, Ouagadougou. Noté 4,0/5 sur 1 avis.')
        self.assertContains(response, 'Très bon attiéké.')
        self.assertNotContains(response, 'Avis masqué')
        self.assertContains(response, 'href="tel:+226 70 00 00 00"')
        self.assertContains(response, 'data-lat="12.3714"')

    def test_map_config_lists_relief_and_satellite_tiles(self):
        with self.settings(MAP_SATELLITE_TILES='https://tuiles.test/sat/{z}/{y}/{x}', MAP_TERRAIN_TILES=''):
            for url in (reverse('core:home'), self.place.get_absolute_url()):
                response = self.client.get(url)
                self.assertContains(response, '<script id="map-config" type="application/json">')
                self.assertContains(response, '"satelliteTiles": "https://tuiles.test/sat/{z}/{y}/{x}"')
                self.assertContains(response, '"terrainTiles": ""')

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
        self.assertContains(response, 'Disallow: /api/')
        self.assertNotContains(response, 'admin')


class StoreLinksAndPhotosTests(TempMediaMixin, TestCase):
    def test_store_buttons_only_when_configured(self):
        with override_settings(PLAY_STORE_URL='', APP_STORE_URL=''):
            self.assertNotContains(self.client.get(reverse('core:home')), 'Google Play')
        with override_settings(PLAY_STORE_URL='https://play.google.com/store/apps/details?id=bf.graillemap', APP_STORE_URL=''):
            response = self.client.get(reverse('core:home'))
        self.assertContains(response, 'href="https://play.google.com/store/apps/details?id=bf.graillemap"')
        self.assertNotContains(response, 'App Store')

    def test_share_image_is_an_absolute_url(self):
        place = make_place()
        PlaceService().add_photo(place, upload())

        response = self.client.get(place.get_absolute_url())

        self.assertContains(response, 'property="og:image" content="http://testserver/media/places/')
        self.assertContains(response, 'data-icon="/static/icons/categories/')
