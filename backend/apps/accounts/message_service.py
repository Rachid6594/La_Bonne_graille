from datetime import datetime, timezone as dt_timezone

from apps.accounts.message_crypto import encrypt_message_text
from apps.accounts.models import DirectMessage, User
from apps.accounts.repositories import FriendRepository, MessageRepository, UserRepository
from apps.core.exceptions import DomainError
from apps.core.services import PlaceService

_EPOCH = datetime(1970, 1, 1, tzinfo=dt_timezone.utc)


class MessageService:
    def __init__(
        self,
        friends: FriendRepository | None = None,
        messages: MessageRepository | None = None,
        users: UserRepository | None = None,
    ) -> None:
        self.friends = friends or FriendRepository()
        self.messages = messages or MessageRepository()
        self.users = users or UserRepository()

    def _get_friend(self, user: User, other_id) -> User:
        other = self.users.get_active(other_id)
        if other is None:
            raise DomainError('Pote introuvable.')
        if user.pk == other.pk:
            raise DomainError("Tu ne peux pas t'écrire à toi-même.")
        if not self.friends.are_friends(user, other):
            raise DomainError('Vous devez être potes pour discuter.')
        return other

    def open_thread(self, user: User, other_id):
        """Messages échangés avec un pote, du plus récent au plus ancien. Les siens passent en lus."""
        other = self._get_friend(user, other_id)
        self.messages.mark_read(user, other)
        return self.messages.thread(user, other)

    def send(self, *, sender: User, recipient_id, text: str = '', place_id=None) -> DirectMessage:
        recipient = self._get_friend(sender, recipient_id)
        text = (text or '').strip()
        place = None
        if place_id is not None:
            place = PlaceService().get_place(place_id)
            if place is None:
                raise DomainError('Lieu introuvable ou non publié.', field='place')
        if not text and place is None:
            raise DomainError('Écris un message ou partage un lieu.', field='text')
        return self.messages.create(
            sender=sender, recipient=recipient, text=encrypt_message_text(text), place=place,
        )

    def list_conversations(self, user: User) -> list[dict]:
        friends = self.friends.list_friends(user)
        if not friends:
            return []
        friend_ids = [friend.pk for friend in friends]
        latest = self.messages.latest_by_friend(user, friend_ids)
        unread = self.messages.unread_by_friend(user, friend_ids)
        rows = [
            {
                'user': friend,
                'last_message': latest.get(friend.pk),
                'unread_count': unread.get(friend.pk, 0),
            }
            for friend in friends
        ]
        rows.sort(
            key=lambda row: row['last_message'].created_at if row['last_message'] else _EPOCH,
            reverse=True,
        )
        return rows
