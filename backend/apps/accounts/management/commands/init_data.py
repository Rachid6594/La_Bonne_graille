"""
Initialisation d'une base neuve : permissions et rôles, puis un compte Super Admin s'il n'y en a aucun.

    python manage.py migrate
    python manage.py init_data --email chef@exemple.bf

Identifiants du Super Admin, par option ou par variable d'environnement :
    --pseudo    DJANGO_SUPERUSER_PSEUDO    (admin par défaut)
    --email     DJANGO_SUPERUSER_EMAIL     (obligatoire en production)
    --password  DJANGO_SUPERUSER_PASSWORD  (obligatoire en production)

Aucun mot de passe n'est écrit dans le code. En développement (DEBUG), sans mot de passe fourni,
la commande en génère un et l'affiche une seule fois. En production, elle refuse de créer le compte
sans email ni mot de passe, et le mot de passe doit passer les règles de Django.
La commande peut être relancée : elle ne recrée rien de ce qui existe.
"""

import os
import secrets

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User
from apps.accounts.rbac import sync_rbac_catalog

DEV_EMAIL = 'admin@graillemap.local'


class Command(BaseCommand):
    help = "Crée les permissions et les rôles, puis un Super Admin s'il n'en existe aucun."

    def add_arguments(self, parser):
        parser.add_argument('--pseudo', help='Pseudo du Super Admin (DJANGO_SUPERUSER_PSEUDO, admin par défaut).')
        parser.add_argument('--email', help='Email du Super Admin (DJANGO_SUPERUSER_EMAIL).')
        parser.add_argument('--password', help='Mot de passe du Super Admin (DJANGO_SUPERUSER_PASSWORD).')
        parser.add_argument(
            '--reset-rbac',
            action='store_true',
            help='Réapplique les permissions par défaut des rôles (écrase les attributions).',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        stats = sync_rbac_catalog(reset_assignments=options['reset_rbac'])
        self.stdout.write(
            f"Rôles et permissions à jour ({stats['permissions_created']} permissions "
            f"et {stats['roles_created']} rôles ajoutés)."
        )

        existing = User.objects.filter(role=User.Role.SUPER_ADMIN).order_by('created_at').first()
        if existing:
            self.stdout.write(f'Un Super Admin existe déjà ({existing.pseudo}), rien à créer.')
            return

        pseudo = (options['pseudo'] or os.environ.get('DJANGO_SUPERUSER_PSEUDO') or 'admin').strip()
        email = (options['email'] or os.environ.get('DJANGO_SUPERUSER_EMAIL') or '').strip().lower()
        password = options['password'] or os.environ.get('DJANGO_SUPERUSER_PASSWORD') or ''

        generated = False
        if settings.DEBUG:
            email = email or DEV_EMAIL
            if not password:
                password = secrets.token_urlsafe(12)
                generated = True
        elif not email or not password:
            raise CommandError(
                'En production, donne l\'email et le mot de passe du Super Admin : '
                '--email et --password, ou DJANGO_SUPERUSER_EMAIL et DJANGO_SUPERUSER_PASSWORD.'
            )

        if User.objects.filter(pseudo__iexact=pseudo).exists() or User.objects.filter(email__iexact=email).exists():
            raise CommandError(
                f'Impossible de créer « {pseudo} » ({email}) : pseudo ou email déjà pris. '
                'Choisis-en d\'autres avec --pseudo et --email.'
            )

        candidate = User(pseudo=pseudo, email=email, role=User.Role.SUPER_ADMIN)
        if not generated:
            try:
                validate_password(password, candidate)
            except ValidationError as exc:
                raise CommandError('Mot de passe refusé : ' + ' '.join(exc.messages)) from exc

        user = User.objects.create_superuser(pseudo=pseudo, email=email, password=password)
        self.stdout.write(self.style.SUCCESS(f'Super Admin créé : {user.pseudo} <{user.email}>'))
        if generated:
            self.stdout.write(self.style.WARNING(
                f'Mot de passe généré (affiché une seule fois, à changer) : {password}'
            ))
