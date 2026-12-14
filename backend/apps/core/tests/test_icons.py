from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.core.icons import library_keys
from apps.core.images import process_icon
from apps.core.models import Category
from apps.core.svg import clean_svg
from apps.core.tests.helpers import ApiTestCase, TempMediaMixin, image_bytes, make_admin, make_category, upload

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" onload="alert(1)">'
    '<script>alert(2)</script>'
    '<a href="https://example.com"><circle r="4"/></a>'
    '<circle cx="32" cy="32" r="20" fill="#e76f51" style="fill: url(https://example.com/x)"/>'
    '<rect width="10" height="10" fill="url(#d)"/>'
    '</svg>'
)


def svg_file(content=SVG, name='icone.svg'):
    return SimpleUploadedFile(name, content.encode('utf-8'), content_type='image/svg+xml')


class CleanSvgTests(TestCase):
    def test_scripts_events_and_outside_links_are_removed(self):
        cleaned = clean_svg(svg_file()).read().decode('utf-8')

        self.assertNotIn('script', cleaned)
        self.assertNotIn('onload', cleaned)
        self.assertNotIn('example.com', cleaned)
        self.assertIn('fill="#e76f51"', cleaned)
        self.assertIn('fill="url(#d)"', cleaned)

    def test_non_svg_files_are_refused(self):
        for content in ('pas du xml', '<html></html>', '<!DOCTYPE svg [<!ENTITY a "b">]><svg/>'):
            with self.subTest(content=content), self.assertRaises(ValidationError):
                clean_svg(svg_file(content))


class IconLibraryTests(TestCase):
    def test_library_lists_the_svg_files(self):
        self.assertIn('poulet', library_keys())
        self.assertIn('plat', library_keys())

    def test_category_falls_back_to_the_default_icon(self):
        category = Category(name='X', slug='x', icon='inconnue', color='#000000')

        self.assertEqual(category.icon_url, '/static/icons/categories/plat.svg')


class AdminCategoryIconApiTests(TempMediaMixin, ApiTestCase):
    def setUp(self):
        super().setUp()
        self.login(make_admin())
        self.category = make_category('garba')

    def test_library_is_listed(self):
        response = self.client.get(reverse('core:admin-category-icons'))

        self.assertEqual(response.status_code, 200)
        keys = [icon['key'] for icon in response.data]
        self.assertIn('poisson', keys)
        self.assertTrue(response.data[0]['url'].startswith('http://testserver/static/icons/categories/'))

    def test_unknown_library_icon_is_refused(self):
        url = reverse('core:admin-category-detail', args=[self.category.pk])

        response = self.client.patch(url, {'icon': 'licorne'}, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertIn('icon', response.data)

    def test_custom_svg_replaces_the_library_icon(self):
        url = reverse('core:admin-category-icon', args=[self.category.pk])

        response = self.client.post(url, {'icon_file': svg_file()}, format='multipart')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['has_custom_icon'])
        self.assertIn('/media/categories/icones/', response.data['icon_url'])
        self.category.refresh_from_db()
        self.assertNotIn(b'script', self.category.icon_file.read())

        response = self.client.delete(url)

        self.assertFalse(response.data['has_custom_icon'])
        self.assertTrue(response.data['icon_url'].endswith('/static/icons/categories/poisson.svg'))

    def test_invalid_svg_is_refused(self):
        url = reverse('core:admin-category-icon', args=[self.category.pk])

        response = self.client.post(url, {'icon_file': svg_file('pas un svg')}, format='multipart')

        self.assertEqual(response.status_code, 400)
        self.assertIn('icon_file', response.data)

    def test_custom_png_replaces_the_library_icon(self):
        url = reverse('core:admin-category-icon', args=[self.category.pk])

        response = self.client.post(
            url,
            {'icon_file': upload('icone.png', image_bytes('PNG'), 'image/png')},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['has_custom_icon'])
        self.assertIn('/media/categories/icones/', response.data['icon_url'])
        self.assertTrue(response.data['icon_url'].endswith('.png'))
        self.category.refresh_from_db()
        self.assertTrue(self.category.icon_file.name.endswith('.png'))


class ProcessIconTests(TestCase):
    def test_png_is_rewritten_as_png(self):
        content = process_icon(upload('icone.png', image_bytes('PNG'), 'image/png'))

        self.assertEqual(content.name, 'icone.png')
        self.assertGreater(len(content.read()), 0)
