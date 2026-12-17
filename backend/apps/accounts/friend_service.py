from django.db import transaction

from apps.accounts.models import FriendRequest, Friendship, User
from apps.accounts.repositories import FriendRepository
from apps.core.exceptions import DomainError
from apps.core.repositories import ReviewRepository


class FriendService:
    def __init__(
        self,
        repository: FriendRepository | None = None,
        reviews: ReviewRepository | None = None,
    ) -> None:
        self.repository = repository or FriendRepository()
        self.reviews = reviews or ReviewRepository()

    def list_friends_with_latest_review(self, user: User) -> list[dict]:
        friends = self.repository.list_friends(user)
        if not friends:
            return []
        latest = self.reviews.latest_published_by_authors([friend.pk for friend in friends])
        return [
            {'user': friend, 'dernier_avis': latest.get(friend.pk)}
            for friend in friends
        ]

    def list_incoming_requests(self, user: User):
        return self.repository.pending_incoming(user)

    @transaction.atomic
    def send_request(self, from_user: User, invitation_code: str) -> FriendRequest:
        to_user = self.repository.get_by_invitation_code(invitation_code)
        if to_user is None:
            raise DomainError("Code d'invitation inconnu.", field='invitation_code')
        if to_user.pk == from_user.pk:
            raise DomainError("Tu ne peux pas t'ajouter toi-même.", field='invitation_code')
        if self.repository.are_friends(from_user, to_user):
            raise DomainError('Vous êtes déjà potes.', field='invitation_code')
        existing = self.repository.get_pending(from_user, to_user)
        if existing is not None:
            return existing
        inverse = self.repository.get_pending(to_user, from_user)
        if inverse is not None:
            # L'autre a déjà demandé : on accepte directement.
            self.repository.accept(inverse)
            inverse.refresh_from_db()
            return inverse
        return self.repository.create_request(from_user, to_user)

    @transaction.atomic
    def respond(self, recipient: User, request_id, *, accepted: bool) -> FriendRequest:
        request = self.repository.get_request_for_recipient(request_id, recipient)
        if request is None:
            raise DomainError('Demande introuvable.')
        if request.status != FriendRequest.Status.PENDING:
            raise DomainError('Cette demande a déjà été traitée.')
        if accepted:
            self.repository.accept(request)
        else:
            self.repository.reject(request)
        request.refresh_from_db()
        return request

    @transaction.atomic
    def remove_friend(self, user: User, other_id) -> None:
        try:
            other = User.objects.get(pk=other_id, is_active=True)
        except User.DoesNotExist as exc:
            raise DomainError('Pote introuvable.') from exc
        if not self.repository.remove_friendship(user, other):
            raise DomainError("Ce compte n'est pas dans tes potes.")

    def rotate_invitation_code(self, user: User) -> User:
        self.repository.rotate_invitation_code(user)
        user.refresh_from_db()
        return user
