from django.core.management.base import BaseCommand

from apps.accounts.rbac import sync_rbac_catalog


class Command(BaseCommand):
    help = 'Synchronise le catalogue de permissions et les rôles système en base.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Réapplique les permissions par défaut (écrase les attributions actuelles).',
        )

    def handle(self, *args, **options):
        stats = sync_rbac_catalog(reset_assignments=options['reset'])
        self.stdout.write(self.style.SUCCESS(
            f"RBAC OK — {stats['permissions_created']} permissions créées, "
            f"{stats['roles_created']} rôles créés."
        ))
