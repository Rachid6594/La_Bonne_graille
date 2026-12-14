from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.admin_api import REFRESH_COOKIE
from apps.accounts.models import User
from apps.core.tests.helpers import ApiTestCase, make_user

PASSWORD = 'Graille-2026-test'


class AdminCookieAuthTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin = make_user('chef', email='chef@example.com', role=User.Role.SUPER_ADMIN)
        self.admin.set_password(PASSWORD)
        self.admin.save()

    def admin_login(self, email='chef@example.com', password=PASSWORD):
        return self.client.post(reverse('accounts:admin-login'), {'email': email, 'password': password})

    def refresh(self):
        return self.client.post(reverse('accounts:admin-token-refresh'))

    def test_login_puts_the_refresh_token_in_a_protected_cookie(self):
        response = self.admin_login()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn('access', response.data)
        self.assertNotIn('refresh', response.data)
        self.assertEqual(response.data['user']['pseudo'], 'chef')
        self.assertEqual(response.data['user']['role'], 'SUPER_ADMIN')
        self.assertIn('place.read', response.data['permissions'])
        cookie = response.cookies[REFRESH_COOKIE]
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Strict')
        self.assertEqual(cookie['path'], '/api/admin/auth/')

    def test_wrong_password_and_non_admin_are_refused_without_cookie(self):
        user = make_user('awa', email='awa@example.com')
        user.set_password(PASSWORD)
        user.save()

        wrong = self.admin_login(password='faux')
        not_admin = self.admin_login(email='awa@example.com')

        self.assertEqual((wrong.status_code, not_admin.status_code), (401, 403))
        self.assertIn('Super Admin', str(not_admin.data['detail']))
        self.assertNotIn(REFRESH_COOKIE, wrong.cookies)
        self.assertNotIn(REFRESH_COOKIE, not_admin.cookies)

    def test_refresh_gives_an_access_token_and_rotates_the_cookie(self):
        first = self.admin_login().cookies[REFRESH_COOKIE].value

        response = self.refresh()

        self.assertEqual(response.status_code, 200, response.data)
        me = self.client.get(reverse('accounts:me'), HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        self.assertEqual(me.data['pseudo'], 'chef')
        second = response.cookies[REFRESH_COOKIE].value
        self.assertNotEqual(first, second)

        # L'ancien jeton a été invalidé par la rotation.
        replay = APIClient()
        replay.cookies[REFRESH_COOKIE] = first
        self.assertEqual(replay.post(reverse('accounts:admin-token-refresh')).status_code, 401)

    def test_refresh_without_session_is_refused(self):
        response = self.refresh()

        self.assertEqual(response.status_code, 401)

    def test_refresh_stops_when_the_account_is_no_longer_admin(self):
        self.admin_login()
        User.objects.filter(pk=self.admin.pk).update(role=User.Role.USER)

        response = self.refresh()

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.cookies[REFRESH_COOKIE].value, '')

    def test_logout_invalidates_the_token_and_deletes_the_cookie(self):
        token = self.admin_login().cookies[REFRESH_COOKIE].value

        response = self.client.post(reverse('accounts:admin-logout'))

        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.cookies[REFRESH_COOKIE].value, '')
        replay = APIClient()
        replay.cookies[REFRESH_COOKIE] = token
        self.assertEqual(replay.post(reverse('accounts:admin-token-refresh')).status_code, 401)
