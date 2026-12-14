import re
import time
from unittest import mock

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import AuthIdentity, User
from apps.accounts.oidc import InvalidIdToken, verify_id_token
from apps.core.models import Place, Review
from apps.core.tests.helpers import ApiTestCase, TempMediaMixin, make_admin, make_place, make_user, upload

PASSWORD = 'mafe-au-poisson-2026'
GOOGLE_CLIENT = 'client-android.apps.googleusercontent.com'

PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def google_token(**claims) -> str:
    now = int(time.time())
    payload = {
        'iss': 'https://accounts.google.com', 'aud': GOOGLE_CLIENT, 'sub': 'google-123',
        'iat': now, 'exp': now + 600, 'email': 'awa@example.com', 'email_verified': True, 'name': 'Awa Ouedraogo',
    }
    payload.update(claims)
    return jwt.encode(payload, PRIVATE_KEY, algorithm='RS256', headers={'kid': 'test'})


def fake_jwks(url):
    """Remplace le téléchargement des clés publiques Google / Apple par notre clé de test."""
    client = mock.Mock()
    client.get_signing_key_from_jwt.return_value = mock.Mock(key=PRIVATE_KEY.public_key())
    return client


class RegisterLoginTests(ApiTestCase):
    def register(self, **data):
        payload = {'pseudo': 'awa', 'email': 'Awa@Example.com', 'password': PASSWORD}
        payload.update(data)
        return self.client.post(reverse('accounts:register'), payload)

    def test_register_returns_tokens_and_profile(self):
        response = self.register()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['user']['email'], 'awa@example.com')
        self.assertEqual(response.data['user']['providers'], ['EMAIL'])
        self.assertTrue(response.data['user']['has_password'])
        me = self.client.get(reverse('accounts:me'), HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        self.assertEqual(me.data['pseudo'], 'awa')

    def test_pseudo_and_email_are_unique_ignoring_case(self):
        self.register()

        same_pseudo = self.register(pseudo='AWA', email='autre@example.com')
        same_email = self.register(pseudo='awa2', email='AWA@example.com')

        self.assertIn('pseudo', same_pseudo.data)
        self.assertIn('email', same_email.data)

    def test_rejects_weak_password_and_bad_pseudo(self):
        self.assertIn('password', self.register(password='123').data)
        self.assertIn('pseudo', self.register(pseudo='a b').data)

    def test_login_with_email(self):
        self.register()
        url = reverse('accounts:login')

        ok = self.client.post(url, {'email': 'AWA@example.com', 'password': PASSWORD})
        wrong = self.client.post(url, {'email': 'awa@example.com', 'password': 'faux'})
        unknown = self.client.post(url, {'email': 'personne@example.com', 'password': PASSWORD})

        self.assertEqual(ok.status_code, 200)
        self.assertIn('refresh', ok.data)
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertIsNotNone(User.objects.get(pseudo='awa').last_login)

    def test_refresh_then_logout_invalidates_the_refresh_token(self):
        refresh = self.register().data['refresh']

        renewed = self.client.post(reverse('accounts:token-refresh'), {'refresh': refresh})
        self.assertEqual(renewed.status_code, 200)

        new_refresh = renewed.data['refresh']
        self.assertEqual(self.client.post(reverse('accounts:logout'), {'refresh': new_refresh}).status_code, 204)
        self.assertEqual(self.client.post(reverse('accounts:token-refresh'), {'refresh': new_refresh}).status_code, 401)

    def test_login_is_rate_limited(self):
        url = reverse('accounts:login')
        statuses = [self.client.post(url, {'email': 'x@example.com', 'password': 'x'}).status_code for _ in range(11)]

        self.assertEqual(statuses[-1], 429)

    def test_login_works_with_a_django_admin_session(self):
        # Le backoffice est sur le même domaine que l'admin Django : son cookie de session ne doit pas
        # imposer de jeton CSRF à la connexion.
        self.register()
        browser = APIClient(enforce_csrf_checks=True)
        browser.force_login(make_admin())

        response = browser.post(reverse('accounts:login'), {'email': 'awa@example.com', 'password': PASSWORD})

        self.assertEqual(response.status_code, 200, response.data)


@override_settings(GOOGLE_CLIENT_IDS=[GOOGLE_CLIENT], APPLE_CLIENT_IDS=['bf.graillemap.app'])
@mock.patch('apps.accounts.oidc._jwks_client', fake_jwks)
class ProviderLoginTests(ApiTestCase):
    def google(self, token, **data):
        return self.client.post(reverse('accounts:login-google'), {'id_token': token, **data})

    def test_first_login_creates_the_account(self):
        response = self.google(google_token())

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['created'])
        user = User.objects.get()
        self.assertEqual((user.pseudo, user.email), ('Awa_Ouedraogo', 'awa@example.com'))
        self.assertFalse(user.has_usable_password())
        self.assertTrue(AuthIdentity.objects.filter(user=user, provider='GOOGLE', provider_uid='google-123').exists())

    def test_next_login_reuses_the_account(self):
        self.google(google_token())

        response = self.google(google_token())

        self.assertFalse(response.data['created'])
        self.assertEqual(User.objects.count(), 1)

    def test_simultaneous_first_logins_reuse_the_same_account(self):
        self.google(google_token())
        identity = AuthIdentity.objects.get()

        # La seconde requête ne voit pas encore l'identité créée par la première.
        with mock.patch('apps.accounts.repositories.AuthIdentityRepository.get', side_effect=[None, identity]):
            response = self.google(google_token())

        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data['created'])
        self.assertEqual(User.objects.count(), 1)

    def test_verified_email_is_linked_to_the_existing_account(self):
        existing = make_user('awa', email='awa@example.com', password=PASSWORD)

        response = self.google(google_token())

        self.assertFalse(response.data['created'])
        self.assertEqual(response.data['user']['id'], str(existing.pk))

    def test_unverified_email_is_not_linked(self):
        make_user('awa', email='awa@example.com')

        response = self.google(google_token(email_verified=False))

        self.assertTrue(response.data['created'])
        self.assertIsNone(User.objects.get(pk=response.data['user']['id']).email)

    def test_rejects_wrong_audience_expired_token_and_disabled_account(self):
        self.assertEqual(self.google(google_token(aud='autre-appli')).status_code, 401)
        self.assertEqual(self.google(google_token(exp=int(time.time()) - 10)).status_code, 401)

        self.google(google_token())
        User.objects.update(is_active=False)
        self.assertEqual(self.google(google_token()).status_code, 401)

    def test_apple_login_with_chosen_pseudo(self):
        token = google_token(iss='https://appleid.apple.com', aud='bf.graillemap.app', sub='apple-9', name=None)

        response = self.client.post(reverse('accounts:login-apple'), {'id_token': token, 'pseudo': 'Awa'})

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['user']['pseudo'], 'Awa')
        self.assertEqual(response.data['user']['providers'], ['APPLE'])

    @override_settings(GOOGLE_CLIENT_IDS=[])
    def test_not_configured(self):
        with self.assertRaisesMessage(InvalidIdToken, 'non configurée'):
            verify_id_token('GOOGLE', google_token())


class AccountTests(TempMediaMixin, ApiTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user('awa', email='awa@example.com', password=PASSWORD)
        self.login(self.user)

    def test_update_profile(self):
        make_user('yao')

        ok = self.client.patch(reverse('accounts:me'), {'pseudo': 'Awa_B', 'notifications_enabled': False})
        taken = self.client.patch(reverse('accounts:me'), {'pseudo': 'YAO'})
        role = self.client.patch(reverse('accounts:me'), {'role': 'SUPER_ADMIN'})

        self.assertEqual((ok.data['pseudo'], ok.data['notifications_enabled']), ('Awa_B', False))
        self.assertEqual(taken.status_code, 400)
        self.assertEqual(role.data['role'], 'USER')

    def test_change_password(self):
        url = reverse('accounts:me-password')

        wrong = self.client.post(url, {'current_password': 'faux', 'new_password': 'nouveau-mot-de-passe-1'})
        weak = self.client.post(url, {'current_password': PASSWORD, 'new_password': '123'})
        ok = self.client.post(url, {'current_password': PASSWORD, 'new_password': 'nouveau-mot-de-passe-1'})

        self.assertEqual(wrong.status_code, 400)
        self.assertIn('new_password', weak.data)
        self.assertEqual(ok.status_code, 200)
        self.assertIn('access', ok.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('nouveau-mot-de-passe-1'))

    def test_avatar_upload_and_removal(self):
        uploaded = self.client.post(reverse('accounts:me-avatar'), {'image': upload()}, format='multipart')

        self.assertEqual(uploaded.status_code, 200, uploaded.data)
        self.assertIn('/media/avatars/', uploaded.data['avatar_url'])

        removed = self.client.delete(reverse('accounts:me-avatar'))
        self.assertIsNone(removed.data['avatar_url'])

    def test_delete_account_keeps_places_but_removes_reviews(self):
        place = make_place(created_by=self.user)
        Review.objects.create(place=make_place(name='Autre'), author=self.user, rating=4)

        response = self.client.delete(reverse('accounts:me'))

        self.assertEqual(response.status_code, 204)
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertFalse(Review.objects.exists())
        self.assertIsNone(Place.objects.get(pk=place.pk).created_by)


class PasswordResetTests(ApiTestCase):
    def test_full_reset_flow(self):
        user = make_user('awa', email='awa@example.com', password=PASSWORD)

        response = self.client.post(reverse('accounts:password-reset'), {'email': 'AWA@example.com'})

        self.assertEqual(response.status_code, 204)
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(r'http://testserver(/compte/mot-de-passe/\S+/)', mail.outbox[0].body).group(1)

        form_page = self.client.get(link, follow=True)
        self.assertContains(form_page, 'Choisis un nouveau mot de passe')
        # Page web : formulaire HTML classique, pas du JSON.
        done = self.client.post(form_page.redirect_chain[-1][0], {
            'new_password1': 'nouveau-mot-de-passe-1', 'new_password2': 'nouveau-mot-de-passe-1',
        }, format='multipart', follow=True)

        self.assertContains(done, 'Mot de passe changé')
        user.refresh_from_db()
        self.assertTrue(user.check_password('nouveau-mot-de-passe-1'))

    def test_mail_server_failure_gives_the_same_answer(self):
        make_user('awa', email='awa@example.com', password=PASSWORD)

        with (
            mock.patch('django.contrib.auth.forms.PasswordResetForm.send_mail', side_effect=OSError),
            mock.patch('apps.accounts.services.logger') as logger,
        ):
            response = self.client.post(reverse('accounts:password-reset'), {'email': 'awa@example.com'})

        self.assertEqual(response.status_code, 204)
        logger.exception.assert_called_once()

    def test_unknown_email_gives_the_same_answer_without_email(self):
        response = self.client.post(reverse('accounts:password-reset'), {'email': 'personne@example.com'})

        self.assertEqual(response.status_code, 204)
        self.assertEqual(mail.outbox, [])


class AdminUserApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.login(make_admin())
        self.user = make_user('awa', email='awa@example.com', password=PASSWORD)

    def test_search_and_promote(self):
        found = self.client.get(reverse('accounts:admin-user-list'), {'q': 'AWA'}).data['results']
        self.assertEqual([u['pseudo'] for u in found], ['awa'])
        self.assertTrue(found[0]['has_password'])

        response = self.client.patch(reverse('accounts:admin-user-detail', args=[self.user.pk]), {'role': 'SUPER_ADMIN'})
        self.assertEqual(response.data['role'], 'SUPER_ADMIN')

    def test_create_user_and_list_roles(self):
        created = self.client.post(
            reverse('accounts:admin-user-list'),
            {
                'pseudo': 'nouveau',
                'email': 'nouveau@example.com',
                'password': 'Graille-2026-test',
                'role': 'USER',
            },
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data['pseudo'], 'nouveau')
        self.assertEqual(created.data['role'], 'USER')

        roles = self.client.get(reverse('accounts:admin-role-list'))
        self.assertEqual(roles.status_code, 200)
        # La route renvoie la matrice complète : catalogue des ressources et actions, puis les rôles.
        self.assertEqual({row['code'] for row in roles.data['roles']}, {'USER', 'SUPER_ADMIN'})
        self.assertIn('place', {row['code'] for row in roles.data['resources']})
        self.assertIn('delete', {row['code'] for row in roles.data['actions']})

    def test_disabling_a_user_logs_them_out(self):
        refresh = self.client.post(reverse('accounts:login'), {'email': 'awa@example.com', 'password': PASSWORD}).data['refresh']

        self.client.patch(reverse('accounts:admin-user-detail', args=[self.user.pk]), {'is_active': False})

        self.assertEqual(self.client.post(reverse('accounts:token-refresh'), {'refresh': refresh}).status_code, 401)

    def test_admin_cannot_demote_or_disable_themself(self):
        url = reverse('accounts:admin-user-detail', args=[self.admin.pk])

        self.assertEqual(self.client.patch(url, {'role': 'USER'}).status_code, 400)
        self.assertEqual(self.client.patch(url, {'is_active': False}).status_code, 400)
