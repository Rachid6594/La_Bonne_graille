from unittest import mock

from django.db import OperationalError
from django.test import TestCase, override_settings


class HealthCheckTests(TestCase):
    # Comme la sonde du conteneur en production : HTTP simple, hôte 127.0.0.1 absent de ALLOWED_HOSTS.
    @override_settings(SECURE_SSL_REDIRECT=True, ALLOWED_HOSTS=['graillemap.example'])
    def test_ok_without_https_nor_known_host(self):
        response = self.client.get('/api/health/', headers={'host': '127.0.0.1:8000'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})

    def test_503_when_the_database_is_down(self):
        with mock.patch('apps.core.middleware.connection.cursor', side_effect=OperationalError('mot de passe')):
            with self.assertLogs('apps.core.middleware', 'ERROR'):
                response = self.client.get('/api/health/')

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'status': 'error'})
