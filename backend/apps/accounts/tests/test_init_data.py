import os
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from apps.accounts.models import Role, User

# Les variables DJANGO_SUPERUSER_* de la machine ne doivent pas changer le résultat des tests.
NO_SUPERUSER_ENV = {key: value for key, value in os.environ.items() if not key.startswith('DJANGO_SUPERUSER_')}


@mock.patch.dict(os.environ, NO_SUPERUSER_ENV, clear=True)
class InitDataTests(TestCase):
    def run_command(self, *args):
        out = StringIO()
        call_command('init_data', *args, stdout=out)
        return out.getvalue()

    def test_creates_roles_and_super_admin(self):
        self.run_command('--pseudo', 'chef', '--email', 'Chef@Example.com', '--password', 'Graille-2026-solide')

        user = User.objects.get(pseudo='chef')
        self.assertEqual(user.role, User.Role.SUPER_ADMIN)
        self.assertEqual(user.email, 'chef@example.com')
        self.assertTrue(user.check_password('Graille-2026-solide'))
        self.assertEqual(set(Role.objects.values_list('code', flat=True)), {'USER', 'SUPER_ADMIN'})

    def test_can_run_twice(self):
        self.run_command('--email', 'chef@example.com', '--password', 'Graille-2026-solide')
        out = self.run_command('--email', 'autre@example.com', '--password', 'Graille-2026-solide')

        self.assertIn('existe déjà', out)
        self.assertEqual(User.objects.filter(role=User.Role.SUPER_ADMIN).count(), 1)

    def test_reads_credentials_from_environment(self):
        env = {
            'DJANGO_SUPERUSER_PSEUDO': 'chef', 'DJANGO_SUPERUSER_EMAIL': 'chef@example.com',
            'DJANGO_SUPERUSER_PASSWORD': 'Graille-2026-solide',
        }
        with mock.patch.dict(os.environ, env):
            self.run_command()

        self.assertTrue(User.objects.get(pseudo='chef').check_password('Graille-2026-solide'))

    def test_production_requires_email_and_password(self):
        with self.assertRaisesMessage(CommandError, 'En production'):
            self.run_command()
        with self.assertRaisesMessage(CommandError, 'En production'):
            self.run_command('--email', 'chef@example.com')

        self.assertFalse(User.objects.exists())

    def test_production_refuses_a_weak_password(self):
        with self.assertRaisesMessage(CommandError, 'Mot de passe refusé'):
            self.run_command('--email', 'chef@example.com', '--password', '1234')

        self.assertFalse(User.objects.exists())

    @override_settings(DEBUG=True)
    def test_development_generates_a_password_when_none_is_given(self):
        out = self.run_command()

        user = User.objects.get(pseudo='admin')
        self.assertEqual(user.role, User.Role.SUPER_ADMIN)
        password = out.rsplit(': ', 1)[1].strip()
        self.assertGreaterEqual(len(password), 16)
        self.assertTrue(user.check_password(password))

    def test_refuses_a_pseudo_already_taken(self):
        User.objects.create_user('admin', email='admin@example.com')

        with self.assertRaisesMessage(CommandError, 'déjà pris'):
            self.run_command('--email', 'chef@example.com', '--password', 'Graille-2026-solide')
