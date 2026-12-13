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

from apps.accounts.models import AuthIdentity
from apps.accounts.oidc import InvalidIdToken
from apps.accounts.serializers import (
    AuthResponseSerializer,
    ImageUploadSerializer,
    LoginSerializer,
    MeSerializer,
    PasswordChangeSerializer,
    PasswordResetRequestSerializer,
    ProviderLoginSerializer,
    RefreshTokenSerializer,
    RegisterSerializer,
)
from apps.accounts.services import AccountService, AuthError, AuthService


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
