import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, pseudo, email=None, password=None, **extra_fields):
        if not pseudo:
            raise ValueError('Le pseudo est obligatoire.')
        email = self.normalize_email(email) or None
        user = self.model(pseudo=pseudo, email=email, **extra_fields)
        # Sans mot de passe (compte Google ou Apple), Django enregistre un mot de passe inutilisable.
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, pseudo, email=None, password=None, **extra_fields):
        extra_fields.setdefault('role', User.Role.ADMIN)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(pseudo, email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Utilisateur du diagramme. Le mot de passe des comptes email est le champ `password` de Django."""

    class Role(models.TextChoices):
        USER = 'USER', 'Utilisateur'
        ADMIN = 'ADMIN', 'Administrateur'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    pseudo = models.CharField(max_length=50, unique=True)
    email = models.EmailField(unique=True, null=True, blank=True)
    avatar_url = models.URLField('avatar', max_length=500, blank=True)
    role = models.CharField('rôle', max_length=10, choices=Role.choices, default=Role.USER)
    notifications_enabled = models.BooleanField('notifications actives', default=True)
    is_active = models.BooleanField('actif', default=True)
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = 'pseudo'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'utilisateur'
        verbose_name_plural = 'utilisateurs'

    def __str__(self) -> str:
        return self.pseudo

    @property
    def is_staff(self) -> bool:
        # Utilisé par l'admin Django : seuls les ADMIN y ont accès.
        return self.role == self.Role.ADMIN


class AuthIdentity(models.Model):
    """IdentiteConnexion : un moyen de connexion (Google, Apple ou email) rattaché à un utilisateur."""

    class Provider(models.TextChoices):
        GOOGLE = 'GOOGLE', 'Google'
        APPLE = 'APPLE', 'Apple'
        EMAIL = 'EMAIL', 'Email'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='identities')
    provider = models.CharField('fournisseur', max_length=10, choices=Provider.choices)
    provider_uid = models.CharField('identifiant chez le fournisseur', max_length=255)
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    class Meta:
        verbose_name = 'identité de connexion'
        verbose_name_plural = 'identités de connexion'
        constraints = [
            models.UniqueConstraint(fields=['provider', 'provider_uid'], name='unique_provider_uid'),
        ]

    def __str__(self) -> str:
        return f'{self.get_provider_display()} : {self.provider_uid}'
