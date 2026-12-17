import secrets
import string
import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


def avatar_upload_to(instance, filename: str) -> str:
    return f'avatars/{uuid.uuid4().hex}.jpg'


_INVITE_ALPHABET = ''.join(c for c in string.ascii_uppercase + string.digits if c not in 'O0IL1')


def generate_invitation_code(length: int = 8) -> str:
    return ''.join(secrets.choice(_INVITE_ALPHABET) for _ in range(length))


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, pseudo, email=None, password=None, **extra_fields):
        if not pseudo:
            raise ValueError('Le pseudo est obligatoire.')
        email = self.normalize_email(email) or None
        extra_fields.setdefault('invitation_code', generate_invitation_code())
        user = self.model(pseudo=pseudo, email=email, **extra_fields)
        # Sans mot de passe (compte Google ou Apple), Django enregistre un mot de passe inutilisable.
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, pseudo, email=None, password=None, **extra_fields):
        # Le backoffice se connecte par email : un admin sans email ne pourrait pas y entrer.
        if not email:
            raise ValueError("L'email est obligatoire pour un compte admin (connexion au backoffice).")
        extra_fields.setdefault('role', User.Role.SUPER_ADMIN)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(pseudo, email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Utilisateur du diagramme. Le mot de passe des comptes email est le champ `password` de Django."""

    class Role(models.TextChoices):
        USER = 'USER', 'Utilisateur'
        SUPER_ADMIN = 'SUPER_ADMIN', 'Super Admin'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    pseudo = models.CharField(max_length=50, unique=True)
    email = models.EmailField(unique=True, null=True, blank=True)
    avatar = models.ImageField('avatar', upload_to=avatar_upload_to, blank=True)
    # Photo fournie par Google à l'inscription, utilisée tant qu'aucun avatar n'est envoyé.
    avatar_url = models.URLField('avatar externe', max_length=500, blank=True)
    role = models.CharField('rôle', max_length=20, choices=Role.choices, default=Role.USER)
    invitation_code = models.CharField('code d’invitation', max_length=12, unique=True)
    notifications_enabled = models.BooleanField('notifications actives', default=True)
    is_active = models.BooleanField('actif', default=True)
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = 'pseudo'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = ['email']  # demandé par createsuperuser

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'utilisateur'
        verbose_name_plural = 'utilisateurs'
        constraints = [
            # « Awa » et « awa » ne peuvent pas coexister (pseudo et email).
            models.UniqueConstraint(Lower('pseudo'), name='unique_pseudo_ci'),
            models.UniqueConstraint(Lower('email'), name='unique_email_ci'),
        ]

    def __str__(self) -> str:
        return self.pseudo

    @property
    def is_staff(self) -> bool:
        # Admin Django + backoffice : comptes avec accès staff (SUPER_ADMIN pour l'instant).
        from apps.accounts.rbac import can_access_backoffice

        return can_access_backoffice(self)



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


class Permission(models.Model):
    """Droit atomique CRUD, ex. place.read."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField('code', max_length=40, unique=True)
    resource = models.CharField('ressource', max_length=20, db_index=True)
    action = models.CharField('action', max_length=10, db_index=True)
    label = models.CharField('libellé', max_length=80)

    class Meta:
        ordering = ['resource', 'action']
        verbose_name = 'permission'
        verbose_name_plural = 'permissions'

    def __str__(self) -> str:
        return self.code


class Role(models.Model):
    """Rôle nommé ; les utilisateurs pointent encore via User.role (code)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField('code', max_length=20, unique=True)
    label = models.CharField('libellé', max_length=80)
    is_system = models.BooleanField('système', default=True)
    permissions = models.ManyToManyField(Permission, related_name='roles', blank=True)
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    class Meta:
        ordering = ['code']
        verbose_name = 'rôle'
        verbose_name_plural = 'rôles'

    def __str__(self) -> str:
        return self.label


class FriendRequest(models.Model):
    """Demande de pote via code d'invitation."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'En attente'
        ACCEPTED = 'ACCEPTED', 'Acceptée'
        REJECTED = 'REJECTED', 'Refusée'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    from_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='friend_requests_sent', verbose_name='de',
    )
    to_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='friend_requests_received', verbose_name='à',
    )
    status = models.CharField(
        'statut', max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True,
    )
    created_at = models.DateTimeField('créé le', auto_now_add=True)
    updated_at = models.DateTimeField('modifié le', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'demande de pote'
        verbose_name_plural = 'demandes de potes'
        constraints = [
            models.CheckConstraint(
                condition=~Q(from_user=models.F('to_user')),
                name='friend_request_not_self',
            ),
            models.UniqueConstraint(
                fields=['from_user', 'to_user'],
                condition=Q(status='PENDING'),
                name='unique_pending_friend_request',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.from_user} → {self.to_user} ({self.status})'


class Friendship(models.Model):
    """Lien de pote symétrique : user_low / user_high triés par UUID."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_low = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='friendships_as_low', verbose_name='utilisateur A',
    )
    user_high = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='friendships_as_high', verbose_name='utilisateur B',
    )
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'pote'
        verbose_name_plural = 'potes'
        constraints = [
            models.CheckConstraint(
                condition=Q(user_low__lt=models.F('user_high')),
                name='friendship_ordered_pair',
            ),
            models.UniqueConstraint(fields=['user_low', 'user_high'], name='unique_friendship'),
        ]

    def __str__(self) -> str:
        return f'{self.user_low} ↔ {self.user_high}'

    @staticmethod
    def ordered_pair(a: User, b: User) -> tuple[User, User]:
        return (a, b) if a.pk < b.pk else (b, a)


class DirectMessage(models.Model):
    """Message simple entre deux potes : texte et/ou lieu partagé."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='messages_sent', verbose_name='expéditeur',
    )
    recipient = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='messages_received', verbose_name='destinataire',
    )
    # Stocké chiffré (prefix enc:v1:…) — voir apps.accounts.message_crypto.
    text = models.TextField('texte', blank=True)
    place = models.ForeignKey(
        'core.Place',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='shared_in_messages',
        verbose_name='lieu partagé',
    )
    created_at = models.DateTimeField('créé le', auto_now_add=True, db_index=True)
    read_at = models.DateTimeField('lu le', null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'message'
        verbose_name_plural = 'messages'
        constraints = [
            models.CheckConstraint(
                condition=~Q(sender=models.F('recipient')),
                name='direct_message_not_self',
            ),
            models.CheckConstraint(
                condition=~Q(text='') | Q(place__isnull=False),
                name='direct_message_text_or_place',
            ),
        ]
        indexes = [
            models.Index(fields=['sender', 'recipient', '-created_at']),
            models.Index(fields=['recipient', 'sender', '-created_at']),
        ]

    def __str__(self) -> str:
        return f'{self.sender} → {self.recipient}'
