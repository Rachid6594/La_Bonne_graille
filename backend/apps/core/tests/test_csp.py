import re

from django.test import TestCase
from django.urls import reverse

from apps.core.tests.helpers import make_place


class ContentSecurityPolicyTests(TestCase):
    def policy(self, response) -> str:
        # Imposée en production, seulement signalée en développement (DJANGO_CSP_REPORT_ONLY).
        return response.headers.get('Content-Security-Policy') or response.headers['Content-Security-Policy-Report-Only']

    def test_inline_scripts_carry_the_page_nonce(self):
        place = make_place()
        for url in ('/', place.get_absolute_url()):
            response = self.client.get(url)
            nonce = re.search(r"'nonce-([^']+)'", self.policy(response)).group(1)
            tags = re.findall(r'<script([^>]*)>', response.content.decode())
            inline = [attrs for attrs in tags if 'src=' not in attrs and 'application/json' not in attrs]

            self.assertTrue(inline, url)
            for attrs in inline:
                self.assertIn(f'nonce="{nonce}"', attrs, url)

    def test_map_tiles_are_allowed(self):
        policy = self.policy(self.client.get('/'))

        self.assertIn('https://tiles.openfreemap.org', policy)
        self.assertIn("frame-ancestors 'none'", policy)

    def test_only_admin_pages_accept_the_openlayers_map(self):
        admin_policy = self.policy(self.client.get(reverse('admin:login')))

        self.assertIn('https://tile.openstreetmap.org', admin_policy)
        self.assertIn('https://cdn.jsdelivr.net/npm/ol@', admin_policy)
        self.assertNotIn('tile.openstreetmap.org', self.policy(self.client.get('/')))
