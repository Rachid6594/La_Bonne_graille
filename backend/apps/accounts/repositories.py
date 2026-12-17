import re
import secrets

from django.db.models import Case, Count, F, Q, When
from django.utils import timezone

from apps.accounts.models import (
    AuthIdentity, DirectMessage, FriendRequest, Friendship, User, generate_invitation_code,
)
from apps.core.repositories.base import BaseRepository

PSEUDO_ALLOWED = re.compile(r'[^\w.-]')


class UserRepository(BaseRepository[User]):
    @property
    def model(self) -> type[User]:
        return User

    def get_active(self, pk) -> User | None:
        return self.model.objects.filter(pk=pk, is_active=True).first()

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


class FriendRepository:
    def get_by_invitation_code(self, code: str) -> User | None:
        code = (code or '').strip().upper()
        if not code:
            return None
        return User.objects.filter(invitation_code__iexact=code, is_active=True).first()

    def are_friends(self, a: User, b: User) -> bool:
        low, high = Friendship.ordered_pair(a, b)
        return Friendship.objects.filter(user_low=low, user_high=high).exists()

    def list_friends(self, user: User):
        links = Friendship.objects.filter(Q(user_low=user) | Q(user_high=user)).select_related(
            'user_low', 'user_high',
        )
        friends = []
        for link in links:
            friends.append(link.user_high if link.user_low_id == user.pk else link.user_low)
        friends.sort(key=lambda u: u.pseudo.lower())
        return friends

    def pending_incoming(self, user: User):
        return (
            FriendRequest.objects.filter(to_user=user, status=FriendRequest.Status.PENDING)
            .select_related('from_user')
            .order_by('-created_at')
        )

    def get_pending(self, from_user: User, to_user: User) -> FriendRequest | None:
        return FriendRequest.objects.filter(
            from_user=from_user, to_user=to_user, status=FriendRequest.Status.PENDING,
        ).first()

    def create_request(self, from_user: User, to_user: User) -> FriendRequest:
        return FriendRequest.objects.create(from_user=from_user, to_user=to_user)

    def get_request_for_recipient(self, pk, recipient: User) -> FriendRequest | None:
        return (
            FriendRequest.objects.select_related('from_user', 'to_user')
            .filter(pk=pk, to_user=recipient)
            .first()
        )

    def accept(self, request: FriendRequest) -> Friendship:
        low, high = Friendship.ordered_pair(request.from_user, request.to_user)
        friendship, _ = Friendship.objects.get_or_create(user_low=low, user_high=high)
        request.status = FriendRequest.Status.ACCEPTED
        request.save(update_fields=['status', 'updated_at'])
        FriendRequest.objects.filter(
            from_user=request.to_user,
            to_user=request.from_user,
            status=FriendRequest.Status.PENDING,
        ).update(status=FriendRequest.Status.REJECTED)
        return friendship

    def reject(self, request: FriendRequest) -> FriendRequest:
        request.status = FriendRequest.Status.REJECTED
        request.save(update_fields=['status', 'updated_at'])
        return request

    def remove_friendship(self, a: User, b: User) -> bool:
        low, high = Friendship.ordered_pair(a, b)
        deleted, _ = Friendship.objects.filter(user_low=low, user_high=high).delete()
        if deleted:
            FriendRequest.objects.filter(
                Q(from_user=a, to_user=b) | Q(from_user=b, to_user=a),
                status=FriendRequest.Status.PENDING,
            ).delete()
        return deleted > 0

    def rotate_invitation_code(self, user: User) -> str:
        used = set(User.objects.exclude(pk=user.pk).values_list('invitation_code', flat=True))
        code = generate_invitation_code()
        while code in used:
            code = generate_invitation_code()
        user.invitation_code = code
        user.save(update_fields=['invitation_code'])
        return code


class MessageRepository:
    """Messages entre potes. Le texte est chiffré en base (apps.accounts.message_crypto)."""

    def thread(self, user: User, other: User):
        return (
            DirectMessage.objects.filter(Q(sender=user, recipient=other) | Q(sender=other, recipient=user))
            .select_related('sender', 'recipient', 'place')
            .order_by('-created_at')
        )

    def mark_read(self, user: User, other: User) -> int:
        return DirectMessage.objects.filter(
            sender=other, recipient=user, read_at__isnull=True,
        ).update(read_at=timezone.now())

    def create(self, **data) -> DirectMessage:
        return DirectMessage.objects.create(**data)

    def latest_by_friend(self, user: User, friend_ids) -> dict:
        """Dernier message échangé avec chaque pote, sans charger tout l'historique."""
        latest = (
            DirectMessage.objects.filter(
                Q(sender=user, recipient_id__in=friend_ids) | Q(recipient=user, sender_id__in=friend_ids),
            )
            .annotate(friend_id=Case(When(sender=user, then=F('recipient_id')), default=F('sender_id')))
            .select_related('sender', 'recipient', 'place')
            .order_by('friend_id', '-created_at')
            .distinct('friend_id')
        )
        return {message.friend_id: message for message in latest}

    def unread_by_friend(self, user: User, friend_ids) -> dict:
        rows = (
            DirectMessage.objects.filter(recipient=user, sender_id__in=friend_ids, read_at__isnull=True)
            .order_by()
            .values('sender_id')
            .annotate(unread=Count('pk'))
        )
        return {row['sender_id']: row['unread'] for row in rows}
