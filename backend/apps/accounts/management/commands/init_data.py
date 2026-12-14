"""
Initialisation de base : permissions / rôles + compte Super Admin.

    python manage.py migrate
    python manage.py init_data

Variables d'environnement (sinon valeurs de démo locales) :
    DJANGO_SUPERUSER_PSEUDO
    DJANGO_SUPERUSER_EMAIL
    DJANGO_SUPERUSER_PASSWORD
"""

import os

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User
from apps.accounts.rbac import sync_rbac_catalog


class Command(BaseCommand):
    help = 'Seed RBAC (permissions + rôles) et crée le Super Admin s’il n’existe pas.'

    def add_arguments(self, parser):
        parser.add_argument('--pseudo', default=os.environ.get('DJANGO_SUPERUSER_PSEUDO', 'admin'))
        parser.add_argument('--email', default=os.environ.get('DJANGO_SUPERUSER_EMAIL', 'admin@graillemap.local'))
        parser.add_argument('--password', default=os.environ.get('DJANGO_SUPERUSER_PASSWORD', 'Admin123!'))
        parser.add_argument(
            '--reset-rbac',
            action='store_true',
            help='Réapplique les permissions par défaut des rôles (écrase les attributions).',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        stats = sync_rbac_catalog(reset_assignments=options['reset_rbac'])
        self.stdout.write(
            f"RBAC : {stats['permissions_created']} permissions créées, "
            f"{stats['roles_created']} rôles créés."
        )

        pseudo = options['pseudo'].strip()
        email = options['email'].strip().lower()
        password = options['password']

        existing = User.objects.filter(role=User.Role.SUPER_ADMIN).order_by('created_at').first()
        if existing:
            self.stdout.write(f'Super Admin déjà présent : {existing.pseudo} <{existing.email}>')
            return

        if User.objects.filter(pseudo__iexact=pseudo).exists() or User.objects.filter(email__iexact=email).exists():
            self.stdout.write(self.style.WARNING(
                f'Impossible de créer « {pseudo} » / {email} : pseudo ou email déjà pris. '
                'Passe --pseudo / --email ou crée le compte avec createsuperuser.'
            ))
            return

        user = User.objects.create_superuser(pseudo=pseudo, email=email, password=password)
        self.stdout.write(self.style.SUCCESS(
            f'Super Admin créé : {user.pseudo} <{user.email}> (mot de passe : celui passé / env)'
        ))
