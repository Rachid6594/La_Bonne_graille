from django.conf import settings
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError

from apps.accounts.api import PublicAuthAPIView
from apps.accounts.models import User
from apps.accounts.permissions import IsAdminRole
from apps.accounts.repositories import UserRepository
from apps.accounts.serializers import (
    AccessTokenSerializer,
    AdminAuthResponseSerializer,
    AdminUserSerializer,
    LoginSerializer,
    MeSerializer,
)
from apps.accounts.services import AccountService, AuthError, AuthService, NotAdminError

# Connexion du backoffice. Le jeton de rafraîchissement vit dans un cookie que le JavaScript ne peut pas lire
# (HttpOnly) : un script injecté dans le backoffice ne peut pas le voler. Le cookie n'est envoyé qu'aux adresses
# /api/admin/auth/ et jamais depuis un autre site (SameSite=Strict), ce qui protège aussi du CSRF.
# Le jeton d'accès (30 min) reste dans la mémoire de la page. L'appli mobile garde /api/auth/.
REFRESH_COOKIE = 'graillemap_admin_refresh'
REFRESH_COOKIE_PATH = '/api/admin/auth/'


def set_refresh_cookie(response: Response, refresh: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        refresh,
        max_age=int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds()),
        path=REFRESH_COOKIE_PATH,
        secure=settings.SESSION_COOKIE_SECURE,  # HTTPS obligatoire en production, comme la session
        httponly=True,
        samesite='Strict',
    )


def delete_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_COOKIE_PATH, samesite='Strict')


class AdminLoginAPIView(PublicAuthAPIView):
    """Connexion au backoffice, réservée aux comptes Administrateur."""

    throttle_scope = 'auth'

    @extend_schema(
        request=LoginSerializer,
        responses={200: AdminAuthResponseSerializer, 401: OpenApiResponse(description='Identifiants incorrects'),
                   403: OpenApiResponse(description="Le compte n'est pas administrateur")},
        tags=['admin'],
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = AuthService().login_admin(**serializer.validated_data)
        except NotAdminError as exc:
            raise PermissionDenied(str(exc)) from exc
        except AuthError as exc:
            raise AuthenticationFailed(str(exc)) from exc
        tokens = AuthService.tokens_for(user)
        response = Response({'access': tokens['access'], 'user': MeSerializer(user, context={'request': request}).data})
        set_refresh_cookie(response, tokens['refresh'])
        return response


class AdminTokenRefreshAPIView(PublicAuthAPIView):
    """Nouveau jeton d'accès à partir du cookie ; le cookie est renouvelé (l'ancien jeton est invalidé)."""

    @extend_schema(
        request=None,
        responses={200: AccessTokenSerializer, 401: OpenApiResponse(description='Pas de session ou session expirée')},
        tags=['admin'],
    )
    def post(self, request):
        refresh = request.COOKIES.get(REFRESH_COOKIE)
        try:
            if not refresh:
                raise AuthError('Pas de session.')
            tokens = AuthService().refresh_admin_tokens(refresh)
        except AuthError as exc:
            response = Response({'detail': str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
            delete_refresh_cookie(response)
            return response
        response = Response({'access': tokens['access']})
        set_refresh_cookie(response, tokens['refresh'])
        return response


class AdminLogoutAPIView(PublicAuthAPIView):
    """Déconnexion du backoffice : invalide le jeton du cookie et supprime le cookie."""

    @extend_schema(request=None, responses={204: None}, tags=['admin'])
    def post(self, request):
        refresh = request.COOKIES.get(REFRESH_COOKIE)
        if refresh:
            try:
                AccountService.revoke_refresh_token(refresh)
            except TokenError:  # jeton déjà expiré ou invalidé : le résultat est le même
                pass
        response = Response(status=status.HTTP_204_NO_CONTENT)
        delete_refresh_cookie(response)
        return response


@extend_schema_view(get=extend_schema(
    tags=['admin'],
    parameters=[
        OpenApiParameter('q', str, description='Recherche dans le pseudo et l\'email'),
        OpenApiParameter('role', str, enum=[c for c, _ in User.Role.choices]),
        OpenApiParameter('is_active', bool),
    ],
))
class AdminUserListAPIView(generics.ListAPIView):
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        params = self.request.query_params
        is_active = params.get('is_active')
        return UserRepository().search(
            query=params.get('q', '').strip(),
            role=params.get('role', ''),
            is_active=None if is_active in (None, '') else is_active.lower() == 'true',
        )


@extend_schema_view(
    get=extend_schema(tags=['admin']),
    patch=extend_schema(tags=['admin']),
)
class AdminUserDetailAPIView(generics.RetrieveUpdateAPIView):
    """Changer le rôle d'un utilisateur ou le désactiver (il est alors déconnecté partout)."""

    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminRole]
    http_method_names = ['get', 'patch']

    def get_queryset(self):
        return UserRepository().search()

    def perform_update(self, serializer):
        user = serializer.instance
        data = serializer.validated_data
        if user == self.request.user and (
            data.get('role', user.role) != User.Role.ADMIN or data.get('is_active', True) is False
        ):
            raise ValidationError('Tu ne peux pas retirer tes propres droits ni désactiver ton compte.')
        AccountService().update_profile(user, **data)
        if data.get('is_active') is False:
            AccountService.revoke_all_tokens(user)
