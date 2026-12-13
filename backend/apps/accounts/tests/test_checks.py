from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from apps.accounts.checks import admin_url_not_default, email_configured


class DeployChecksTests(SimpleTestCase):
    @override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
    def test_warns_without_mail_server(self):
        self.assertEqual([w.id for w in email_configured(None)], ['graillemap.W001'])

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend')
    def test_mail_server_configured(self):
        self.assertEqual(email_configured(None), [])

    @override_settings(ADMIN_URL='admin/')
    def test_warns_when_admin_is_at_the_default_address(self):
        self.assertEqual([w.id for w in admin_url_not_default(None)], ['graillemap.W002'])

    @override_settings(ADMIN_URL='gestion-4f2a9c/')
    def test_admin_at_a_custom_address(self):
        self.assertEqual(admin_url_not_default(None), [])

    def test_admin_is_served_at_the_configured_address(self):
        from django.conf import settings

        self.assertEqual(reverse('admin:index'), '/' + settings.ADMIN_URL)
