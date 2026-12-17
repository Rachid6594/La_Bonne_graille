from datetime import datetime, timezone as dt_timezone

from django.db.models import Q
from django.utils import timezone

from apps.accounts.message_crypto import encrypt_message_text
from apps.accounts.models import DirectMessage, User
from apps.accounts.repositories import FriendRepository
from apps.core.exceptions import DomainError
from apps.core.services import PlaceService

_EPOCH = datetime(1970, 1, 1, tzinfo=dt_timezone.utc)


class MessageService:
    def __init__(self, friends: FriendRepository | None = None) -> None:
        self.friends = friends or FriendRepository()

    def _require_friend(self, a: User, b: User) -> None:
        if a.pk == b.pk:
            raise DomainError('Tu ne peux pas t’écrire à toi-même.')
        if not self.friends.are_friends(a, b):
            raise DomainError('Vous devez être potes pour discuter.')

    def list_thread(self, user: User, other_id):
        other = User.objects.filter(pk=other_id, is_active=True).first()
        if other is None:
            raise DomainError('Pote introuvable.')
        self._require_friend(user, other)
        return (
            DirectMessage.objects.filter(
                Q(sender=user, recipient=other) | Q(sender=other, recipient=user),
            )
            .select_related('sender', 'recipient', 'place')
            .order_by('-created_at')
        )

    def mark_read(self, user: User, other: User) -> int:
        return DirectMessage.objects.filter(
            sender=other, recipient=user, read_at__isnull=True,
        ).update(read_at=timezone.now())

    def send(self, *, sender: User, recipient_id, text: str = '', place_id=None) -> DirectMessage:
        recipient = User.objects.filter(pk=recipient_id, is_active=True).first()
        if recipient is None:
            raise DomainError('Pote introuvable.')
        self._require_friend(sender, recipient)
        text = (text or '').strip()
        place = None
        if place_id is not None:
            place = PlaceService().get_place(place_id)
            if place is None:
                raise DomainError('Lieu introuvable ou non publié.', field='place')
        if not text and place is None:
            raise DomainError('Écris un message ou partage un lieu.', field='text')
        return DirectMessage.objects.create(
            sender=sender,
            recipient=recipient,
            text=encrypt_message_text(text),
            place=place,
        )

    def list_conversations(self, user: User) -> list[dict]:
        friends = self.friends.list_friends(user)
        if not friends:
            return []
        friend_ids = [f.pk for f in friends]
        # Dernier message par pote : on prend les messages récents impliquant l'utilisateur.
        messages = (
            DirectMessage.objects.filter(
                Q(sender=user, recipient_id__in=friend_ids)
                | Q(recipient=user, sender_id__in=friend_ids),
            )
            .select_related('sender', 'recipient', 'place')
            .order_by('-created_at')
        )
        latest: dict = {}
        unread: dict[object, int] = {fid: 0 for fid in friend_ids}
        for msg in messages:
            other_id = msg.recipient_id if msg.sender_id == user.pk else msg.sender_id
            if other_id not in latest:
                latest[other_id] = msg
            if msg.recipient_id == user.pk and msg.read_at is None:
                unread[other_id] = unread.get(other_id, 0) + 1
        rows = []
        for friend in friends:
            rows.append({
                'user': friend,
                'last_message': latest.get(friend.pk),
                'unread_count': unread.get(friend.pk, 0),
            })
        rows.sort(
            key=lambda r: r['last_message'].created_at if r['last_message'] else _EPOCH,
            reverse=True,
        )
        return rows
