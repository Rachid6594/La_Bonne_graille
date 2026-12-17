from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError

from apps.accounts.friend_service import FriendService
from apps.accounts.message_service import MessageService
from apps.accounts.models import AuthIdentity
from apps.accounts.oidc import InvalidIdToken
from apps.accounts.serializers import (
    AuthResponseSerializer,
    ConversationSerializer,
    DirectMessageCreateSerializer,
    DirectMessageSerializer,
    FriendRequestCreateSerializer,
    FriendRequestRespondSerializer,
    FriendRequestSerializer,
    FriendSerializer,
    ImageUploadSerializer,
    LoginSerializer,
    MeSerializer,
    PasswordChangeSerializer,
    PasswordResetRequestSerializer,
    ProviderLoginSerializer,
    RefreshTokenSerializer,
    RegisterSerializer,
)
from apps.core.pagination import StandardPagination
from apps.accounts.services import AccountService, AuthError, AuthService
from apps.core.exceptions import DomainError


def auth_response(request, user, created: bool | None = None, http_status=status.HTTP_200_OK) -> Response:
    data = {**AuthService.tokens_for(user), 'user': MeSerializer(user, context={'request': request}).data}
    if created is not None:
        data['created'] = created
    return Response(data, status=http_status)


class PublicAuthAPIView(APIView):
    """
    Point d'entrée ouvert à tous (inscription, connexion...). Seule l'authentification JWT est gardée (elle
    donne les réponses 401) : la session de l'admin Django, sur le même domaine que le backoffice, imposerait
    un jeton CSRF que l'appli et le backoffice n'envoient pas (« CSRF token missing » à la connexion).
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [AllowAny]


class RegisterAPIView(PublicAuthAPIView):
    throttle_scope = 'auth'

    @extend_schema(request=RegisterSerializer, responses={201: AuthResponseSerializer}, tags=['auth'])
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AuthService().register_with_email(**serializer.validated_data)
        return auth_response(request, user, http_status=status.HTTP_201_CREATED)


class LoginAPIView(PublicAuthAPIView):
    throttle_scope = 'auth'

    @extend_schema(request=LoginSerializer, responses={200: AuthResponseSerializer}, tags=['auth'])
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AuthService().login_with_email(**serializer.validated_data)
        if user is None:
            raise AuthenticationFailed('Email ou mot de passe incorrect.')
        return auth_response(request, user)


class ProviderLoginAPIView(PublicAuthAPIView):
    """Connexion Google ou Apple : l'appli envoie le jeton d'identité obtenu avec le SDK du fournisseur."""

    throttle_scope = 'auth'
    provider = ''

    @extend_schema(request=ProviderLoginSerializer, responses={200: AuthResponseSerializer}, tags=['auth'])
    def post(self, request):
        serializer = ProviderLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user, created = AuthService().login_with_provider(
                self.provider, serializer.validated_data['id_token'], serializer.validated_data.get('pseudo', ''),
            )
        except (InvalidIdToken, AuthError) as exc:
            raise AuthenticationFailed(str(exc)) from exc
        return auth_response(request, user, created=created)


class GoogleLoginAPIView(ProviderLoginAPIView):
    provider = AuthIdentity.Provider.GOOGLE


class AppleLoginAPIView(ProviderLoginAPIView):
    provider = AuthIdentity.Provider.APPLE


class LogoutAPIView(PublicAuthAPIView):
    """Invalide le jeton de rafraîchissement (l'appli supprime aussi ses jetons de son côté)."""


    @extend_schema(request=RefreshTokenSerializer, responses={204: None}, tags=['auth'])
    def post(self, request):
        serializer = RefreshTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            AccountService.revoke_refresh_token(serializer.validated_data['refresh'])
        except TokenError:
            pass  # jeton déjà expiré ou invalidé : le résultat est le même
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetRequestAPIView(PublicAuthAPIView):
    """Envoie un lien de réinitialisation par email. Répond toujours 204 (on ne révèle pas si l'email existe)."""

    throttle_scope = 'auth'

    @extend_schema(request=PasswordResetRequestSerializer, responses={204: None}, tags=['auth'])
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        AccountService.send_password_reset(serializer.validated_data['email'], request)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=['compte'])
class MeAPIView(generics.RetrieveUpdateDestroyAPIView):
    """Profil de l'utilisateur connecté. DELETE supprime définitivement le compte."""

    serializer_class = MeSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ['get', 'patch', 'delete']

    def get_object(self):
        return self.request.user

    def perform_update(self, serializer):
        AccountService().update_profile(self.request.user, **serializer.validated_data)

    def perform_destroy(self, instance):
        AccountService().delete_account(instance)


class PasswordChangeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=PasswordChangeSerializer, responses={200: AuthResponseSerializer}, tags=['compte'])
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        AccountService().change_password(request.user, serializer.validated_data['new_password'])
        # Les anciens jetons sont invalidés : on renvoie une nouvelle paire.
        return auth_response(request, request.user)


class AvatarAPIView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_scope = 'uploads'

    @extend_schema(request=ImageUploadSerializer, responses={200: MeSerializer}, tags=['compte'])
    def post(self, request):
        serializer = ImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = AccountService().set_avatar(request.user, serializer.validated_data['image'])
        except DjangoValidationError as exc:
            raise ValidationError({'image': exc.messages}) from exc
        return Response(MeSerializer(user, context={'request': request}).data)

    @extend_schema(responses={200: MeSerializer}, tags=['compte'])
    def delete(self, request):
        user = AccountService().remove_avatar(request.user)
        return Response(MeSerializer(user, context={'request': request}).data)


class InvitationCodeRotateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: MeSerializer}, tags=['compte'])
    def post(self, request):
        user = FriendService().rotate_invitation_code(request.user)
        return Response(MeSerializer(user, context={'request': request}).data)


class FriendListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: FriendSerializer(many=True)}, tags=['potes'])
    def get(self, request):
        rows = FriendService().list_friends_with_latest_review(request.user)
        return Response(FriendSerializer(rows, many=True, context={'request': request}).data)


class FriendDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None}, tags=['potes'])
    def delete(self, request, user_id):
        try:
            FriendService().remove_friend(request.user, user_id)
        except DomainError as exc:
            raise ValidationError({exc.field or 'detail': [exc.message]}) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class FriendRequestListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: FriendRequestSerializer(many=True)}, tags=['potes'])
    def get(self, request):
        rows = FriendService().list_incoming_requests(request.user)
        return Response(
            FriendRequestSerializer(
                [{'id': r.id, 'from_user': r.from_user, 'status': r.status, 'created_at': r.created_at} for r in rows],
                many=True,
                context={'request': request},
            ).data,
        )

    @extend_schema(
        request=FriendRequestCreateSerializer,
        responses={201: FriendRequestSerializer},
        tags=['potes'],
    )
    def post(self, request):
        writer = FriendRequestCreateSerializer(data=request.data)
        writer.is_valid(raise_exception=True)
        try:
            friend_request = FriendService().send_request(
                request.user, writer.validated_data['invitation_code'],
            )
        except DomainError as exc:
            raise ValidationError({exc.field or 'detail': [exc.message]}) from exc
        return Response(
            FriendRequestSerializer(
                {
                    'id': friend_request.id,
                    'from_user': friend_request.from_user,
                    'status': friend_request.status,
                    'created_at': friend_request.created_at,
                },
                context={'request': request},
            ).data,
            status=status.HTTP_201_CREATED,
        )


class FriendRequestRespondAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=FriendRequestRespondSerializer,
        responses={200: FriendRequestSerializer},
        tags=['potes'],
    )
    def patch(self, request, pk):
        writer = FriendRequestRespondSerializer(data=request.data)
        writer.is_valid(raise_exception=True)
        try:
            friend_request = FriendService().respond(
                request.user, pk, accepted=writer.validated_data['accepted'],
            )
        except DomainError as exc:
            raise ValidationError({exc.field or 'detail': [exc.message]}) from exc
        return Response(
            FriendRequestSerializer(
                {
                    'id': friend_request.id,
                    'from_user': friend_request.from_user,
                    'status': friend_request.status,
                    'created_at': friend_request.created_at,
                },
                context={'request': request},
            ).data,
        )


class ConversationListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ConversationSerializer(many=True)}, tags=['messages'])
    def get(self, request):
        rows = MessageService().list_conversations(request.user)
        return Response(ConversationSerializer(rows, many=True, context={'request': request}).data)


class FriendMessageListCreateAPIView(APIView):
    """Fil de discussion avec un pote. POST : texte et/ou lieu partagé."""

    permission_classes = [IsAuthenticated]
    throttle_scope = 'messages'

    @extend_schema(responses={200: DirectMessageSerializer(many=True)}, tags=['messages'])
    def get(self, request, user_id):
        service = MessageService()
        try:
            queryset = service.list_thread(request.user, user_id)
            from apps.accounts.models import User

            peer = User.objects.filter(pk=user_id).first()
            if peer is not None:
                service.mark_read(request.user, peer)
        except DomainError as exc:
            raise ValidationError({exc.field or 'detail': [exc.message]}) from exc
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(
            DirectMessageSerializer(page, many=True, context={'request': request}).data,
        )

    @extend_schema(
        request=DirectMessageCreateSerializer,
        responses={201: DirectMessageSerializer},
        tags=['messages'],
    )
    def post(self, request, user_id):
        writer = DirectMessageCreateSerializer(data=request.data)
        writer.is_valid(raise_exception=True)
        try:
            message = MessageService().send(
                sender=request.user,
                recipient_id=user_id,
                text=writer.validated_data.get('text', ''),
                place_id=writer.validated_data.get('place'),
            )
        except DomainError as exc:
            raise ValidationError({exc.field or 'detail': [exc.message]}) from exc
        message = (
            type(message).objects.select_related('sender', 'recipient', 'place')
            .get(pk=message.pk)
        )
        return Response(
            DirectMessageSerializer(message, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )
