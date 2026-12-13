import re
import secrets

from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import AuthIdentity, User
from apps.core.repositories.base import BaseRepository

PSEUDO_ALLOWED = re.compile(r'[^\w.-]')


class UserRepository(BaseRepository[User]):
    @property
    def model(self) -> type[User]:
        return User

    def touch_last_login(self, user: User) -> None:
        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])

    def get_by_email(self, email: str | None) -> User | None:
        if not email:
            return None
        return self.model.objects.filter(email__iexact=email).first()

    def email_taken(self, email: str, exclude=None) -> bool:
        queryset = self.model.objects.filter(email__iexact=email)
        if exclude is not None:
            queryset = queryset.exclude(pk=exclude.pk)
        return queryset.exists()

    def pseudo_taken(self, pseudo: str, exclude=None) -> bool:
        queryset = self.model.objects.filter(pseudo__iexact=pseudo)
        if exclude is not None:
            queryset = queryset.exclude(pk=exclude.pk)
        return queryset.exists()

    def available_pseudo(self, wish: str) -> str:
        """Pseudo libre proche de `wish` (caractères nettoyés, chiffres ajoutés si déjà pris)."""
        base = PSEUDO_ALLOWED.sub('', wish.replace(' ', '_'))[:24]
        if len(base) < 3:
            base = 'gourmet'
        candidate = base
        while self.pseudo_taken(candidate):
            candidate = f'{base}{secrets.randbelow(9000) + 1000}'
        return candidate

    def create_user(self, **fields) -> User:
        return self.model.objects.create_user(**fields)

    def search(self, query: str = '', role: str = '', is_active: bool | None = None):
        queryset = self.model.objects.all()
        if query:
            queryset = queryset.filter(Q(pseudo__icontains=query) | Q(email__icontains=query))
        if role:
            queryset = queryset.filter(role=role)
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)
        return queryset.prefetch_related('identities')


class AuthIdentityRepository(BaseRepository[AuthIdentity]):
    @property
    def model(self) -> type[AuthIdentity]:
        return AuthIdentity

    def get(self, provider: str, provider_uid: str) -> AuthIdentity | None:
        return (
            self.model.objects.select_related('user')
            .filter(provider=provider, provider_uid=provider_uid)
            .first()
        )
