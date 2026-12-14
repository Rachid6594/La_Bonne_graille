from django.conf import settings
from django.contrib.auth.forms import PasswordResetForm
import logging
import smtplib

from django.db import IntegrityError, transaction
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import AuthIdentity, User
from apps.accounts.oidc import verify_id_token
from apps.accounts.rbac import can_access_backoffice
from apps.accounts.repositories import AuthIdentityRepository, UserRepository
from apps.core.images import process_image
from apps.core.signals import delete_after_commit


logger = logging.getLogger(__name__)


class AuthError(Exception):
    pass


class NotAdminError(AuthError):
    """Identifiants corrects, mais le compte n'a pas accès au backoffice."""


class AuthService:
    """Inscription, connexion (email, Google, Apple) et jetons JWT."""

    def __init__(self, users=None, identities=None, verifier=None) -> None:
        self.users = users or UserRepository()
        self.identities = identities or AuthIdentityRepository()
        self.verifier = verifier or verify_id_token

    @transaction.atomic
    def register_with_email(self, *, pseudo: str, email: str, password: str) -> User:
        email = email.strip().lower()
        user = self.users.create_user(pseudo=pseudo, email=email, password=password)
        self.identities.create(user=user, provider=AuthIdentity.Provider.EMAIL, provider_uid=email)
        return user

    def login_with_email(self, email: str, password: str) -> User | None:
        user = self.users.get_by_email(email.strip())
        if user is None:
            # Même coût qu'une vraie vérification, pour ne pas révéler quels emails existent.
            User().set_password(password)
            return None
        if not user.check_password(password) or not user.is_active:
            return None
        return user

    def login_with_provider(self, provider: str, id_token: str, pseudo: str = '') -> tuple[User, bool]:
        """Renvoie (utilisateur, créé ?). Lève InvalidIdToken ou AuthError."""
        claims = self.verifier(provider, id_token)
        try:
            with transaction.atomic():
                return self._login_with_claims(provider, claims, pseudo)
        except IntegrityError:
            # Deux premières connexions simultanées (double appui, nouvel essai réseau) :
            # l'autre requête vient de créer l'identité, on la réutilise.
            identity = self.identities.get(provider, claims['sub'])
            if identity is None:
                raise
            self._ensure_active(identity.user)
            return identity.user, False

    def _login_with_claims(self, provider: str, claims: dict, pseudo: str) -> tuple[User, bool]:
        identity = self.identities.get(provider, claims['sub'])
        if identity is not None:
            self._ensure_active(identity.user)
            return identity.user, False

        email = (claims.get('email') or '').strip().lower() or None
        email_verified = claims.get('email_verified') in (True, 'true')
        # Un email vérifié par Google ou Apple rattache la connexion au compte existant.
        user = self.users.get_by_email(email) if email and email_verified else None
        created = user is None
        if created:
            user = self.users.create_user(
                pseudo=self.users.available_pseudo(pseudo or claims.get('name') or (email or '').split('@')[0]),
                email=email if email_verified else None,
                password=None,
                avatar_url=claims.get('picture', '') if provider == AuthIdentity.Provider.GOOGLE else '',
            )
        self._ensure_active(user)
        self.identities.create(user=user, provider=provider, provider_uid=claims['sub'])
        return user, created

    def login_admin(self, email: str, password: str) -> User:
        """Connexion au backoffice. Lève AuthError (identifiants) ou NotAdminError (rôle)."""
        user = self.login_with_email(email, password)
        if user is None:
            raise AuthError('Email ou mot de passe incorrect.')
        if not can_access_backoffice(user):
            raise NotAdminError(
                "Ce compte n'a pas accès au backoffice : il faut le rôle Super Admin."
            )
        return user

    def refresh_admin_tokens(self, refresh: str) -> dict:
        """
        Nouveau couple de jetons du backoffice ; l'ancien jeton de rafraîchissement est invalidé.
        Refuse (AuthError) un jeton expiré ou déjà utilisé, et un compte désactivé ou sans accès staff.
        """
        try:
            token = RefreshToken(refresh)
        except TokenError as exc:
            raise AuthError('Session expirée.') from exc
        user_id = token.get(jwt_settings.USER_ID_CLAIM)
        user = self.users.get_by_id(user_id) if user_id else None
        token.blacklist()
        if user is None or not can_access_backoffice(user):
            raise AuthError('Session expirée.')
        renewed = RefreshToken.for_user(user)
        return {'access': str(renewed.access_token), 'refresh': str(renewed)}

    @staticmethod
    def tokens_for(user: User) -> dict:
        """Jetons d'une connexion réussie. Met à jour last_login, que simplejwt ne gère que dans ses propres vues."""
        UserRepository().touch_last_login(user)
        refresh = RefreshToken.for_user(user)
        return {'access': str(refresh.access_token), 'refresh': str(refresh)}

    @staticmethod
    def _ensure_active(user: User) -> None:
        if not user.is_active:
            raise AuthError('Ce compte est désactivé.')


class AccountService:
    """Profil, mot de passe, avatar et suppression du compte."""

    def __init__(self, users=None, identities=None) -> None:
        self.users = users or UserRepository()
        self.identities = identities or AuthIdentityRepository()

    @transaction.atomic
    def create_user(
        self,
        *,
        pseudo: str,
        email: str,
        password: str,
        role: str = User.Role.USER,
    ) -> User:
        """Compte créé depuis le backoffice (email + mot de passe + rôle)."""
        email = email.strip().lower()
        user = self.users.create_user(pseudo=pseudo, email=email, password=password, role=role)
        self.identities.create(user=user, provider=AuthIdentity.Provider.EMAIL, provider_uid=email)
        return user

    def update_profile(self, user: User, **fields) -> User:
        return self.users.update(user, **fields)

    @transaction.atomic
    def change_password(self, user: User, new_password: str) -> None:
        user.set_password(new_password)
        user.save(update_fields=['password'])
        self.revoke_all_tokens(user)

    @transaction.atomic
    def set_avatar(self, user: User, uploaded) -> User:
        content = process_image(uploaded, max_side=512)
        old = user.avatar
        if old:
            delete_after_commit(old)
        user.avatar.save(content.name, content, save=False)
        user.save(update_fields=['avatar'])
        return user

    def remove_avatar(self, user: User) -> User:
        if user.avatar:
            delete_after_commit(user.avatar)
            user.avatar = ''
            user.save(update_fields=['avatar'])
        return user

    @transaction.atomic
    def delete_account(self, user: User) -> None:
        # Les avis, favoris et signalements partent avec le compte ; les lieux restent (créateur vidé).
        self.revoke_all_tokens(user)
        self.users.delete(user)

    @staticmethod
    def revoke_all_tokens(user: User) -> None:
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)

    @staticmethod
    def send_password_reset(email: str, request) -> None:
        """Envoie le lien de réinitialisation si un compte actif avec mot de passe existe (sinon rien)."""
        form = PasswordResetForm({'email': email})
        if not form.is_valid():
            return
        try:
            form.save(
                request=request,
                use_https=request.is_secure(),
                subject_template_name='accounts/password_reset_subject.txt',
                email_template_name='accounts/password_reset_email.txt',
                extra_email_context={'site_name': settings.SITE_NAME},
            )
        except (smtplib.SMTPException, OSError):
            # Même réponse que pour un email inconnu : une erreur 500 révélerait que le compte existe.
            logger.exception("Envoi de l'email de réinitialisation impossible.")

    @staticmethod
    def revoke_refresh_token(token: str) -> None:
        RefreshToken(token).blacklist()
