from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.core.models import MapSettings
from apps.core.tests.helpers import make_admin


SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<circle cx="32" cy="32" r="30" fill="#C8F52E"/></svg>'
)


class MapAppearanceTests(APITestCase):
    def test_public_returns_default_icon(self):
        response = self.client.get(reverse('core:map-appearance'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('user_location_icon_url', response.data)
        self.assertFalse(response.data['has_custom_user_location_icon'])
        self.assertIn('icons/map/moi.svg', response.data['user_location_icon_url'])

    def test_admin_can_upload_and_reset(self):
        self.client.force_authenticate(make_admin())
        upload = SimpleUploadedFile('moi.svg', SVG.encode(), content_type='image/svg+xml')
        posted = self.client.post(
            reverse('core:admin-user-location-icon'),
            {'icon_file': upload},
            format='multipart',
        )
        self.assertEqual(posted.status_code, 200, posted.data)
        self.assertTrue(posted.data['has_custom_user_location_icon'])
        self.assertTrue(MapSettings.load().user_location_icon)

        deleted = self.client.delete(reverse('core:admin-user-location-icon'))
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(deleted.data['has_custom_user_location_icon'])
