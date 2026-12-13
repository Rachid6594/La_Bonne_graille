from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.accounts'
    label = 'accounts'
    verbose_name = 'Comptes'

    def ready(self):
        from apps.accounts import checks, signals  # noqa: F401  (contrôles et receivers)
