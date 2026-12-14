import os
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.accounts.models import AuthIdentity, User


class UserTests(TestCase):
    def test_user_without_password_cannot_log_in_with_password(self):
        user = User.objects.create_user('awa', email='')

        self.assertFalse(user.has_usable_password())
        self.assertIsNone(user.email)
        self.assertFalse(user.is_staff)

    def test_several_users_without_email(self):
        User.objects.create_user('awa')
        User.objects.create_user('yao')

        self.assertEqual(User.objects.filter(email__isnull=True).count(), 2)

    def test_superuser_is_admin(self):
        admin = User.objects.create_superuser('admin', 'admin@example.com', 'un-mot-de-passe-solide')

        self.assertEqual(admin.role, User.Role.SUPER_ADMIN)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.check_password('un-mot-de-passe-solide'))

    def test_superuser_needs_an_email_for_the_backoffice(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser('admin', password='un-mot-de-passe-solide')

    @mock.patch.dict(os.environ, {
        'DJANGO_SUPERUSER_PSEUDO': 'chef', 'DJANGO_SUPERUSER_EMAIL': 'chef@example.com',
        'DJANGO_SUPERUSER_PASSWORD': 'un-mot-de-passe-solide',
    })
    def test_createsuperuser_command_asks_for_the_email(self):
        call_command('createsuperuser', interactive=False, stdout=StringIO())

        self.assertEqual(User.objects.get(pseudo='chef').email, 'chef@example.com')

    def test_provider_uid_is_unique_per_provider(self):
        AuthIdentity.objects.create(
            user=User.objects.create_user('awa'), provider=AuthIdentity.Provider.GOOGLE, provider_uid='123',
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            AuthIdentity.objects.create(
                user=User.objects.create_user('yao'), provider=AuthIdentity.Provider.GOOGLE, provider_uid='123',
            )
