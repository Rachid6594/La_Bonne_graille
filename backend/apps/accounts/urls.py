from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts import admin_api, api, views

app_name = 'accounts'

urlpatterns = [
    # Connexion
    path('api/auth/register/', api.RegisterAPIView.as_view(), name='register'),
    path('api/auth/login/', api.LoginAPIView.as_view(), name='login'),
    path('api/auth/google/', api.GoogleLoginAPIView.as_view(), name='login-google'),
    path('api/auth/apple/', api.AppleLoginAPIView.as_view(), name='login-apple'),
    path('api/auth/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('api/auth/logout/', api.LogoutAPIView.as_view(), name='logout'),
    path('api/auth/password-reset/', api.PasswordResetRequestAPIView.as_view(), name='password-reset'),
    # Compte de l'utilisateur connecté
    path('api/me/', api.MeAPIView.as_view(), name='me'),
    path('api/me/password/', api.PasswordChangeAPIView.as_view(), name='me-password'),
    path('api/me/avatar/', api.AvatarAPIView.as_view(), name='me-avatar'),
    path(
        'api/me/invitation-code/rotate/',
        api.InvitationCodeRotateAPIView.as_view(),
        name='me-invitation-code-rotate',
    ),
    path('api/friends/', api.FriendListAPIView.as_view(), name='friend-list'),
    path(
        'api/friends/requests/',
        api.FriendRequestListCreateAPIView.as_view(),
        name='friend-request-list',
    ),
    path(
        'api/friends/requests/<uuid:pk>/',
        api.FriendRequestRespondAPIView.as_view(),
        name='friend-request-respond',
    ),
    path(
        'api/friends/<uuid:user_id>/messages/',
        api.FriendMessageListCreateAPIView.as_view(),
        name='friend-messages',
    ),
    path('api/friends/<uuid:user_id>/', api.FriendDetailAPIView.as_view(), name='friend-detail'),
    path('api/conversations/', api.ConversationListAPIView.as_view(), name='conversation-list'),
    # Administration (backoffice)
    path('api/admin/auth/login/', admin_api.AdminLoginAPIView.as_view(), name='admin-login'),
    path('api/admin/auth/refresh/', admin_api.AdminTokenRefreshAPIView.as_view(), name='admin-token-refresh'),
    path('api/admin/auth/logout/', admin_api.AdminLogoutAPIView.as_view(), name='admin-logout'),
    path('api/admin/users/', admin_api.AdminUserListAPIView.as_view(), name='admin-user-list'),
    path('api/admin/users/<uuid:pk>/', admin_api.AdminUserDetailAPIView.as_view(), name='admin-user-detail'),
    path('api/admin/roles/', admin_api.AdminRoleListAPIView.as_view(), name='admin-role-list'),
    path(
        'api/admin/roles/<str:code>/permissions/',
        admin_api.AdminRolePermissionsAPIView.as_view(),
        name='admin-role-permissions',
    ),
    # Pages web du lien « mot de passe oublié »
    path(
        'compte/mot-de-passe/<uidb64>/<token>/',
        views.PasswordResetConfirmWebView.as_view(),
        name='password-reset-confirm',
    ),
    path(
        'compte/mot-de-passe/termine/',
        views.PasswordResetCompleteWebView.as_view(),
        name='password-reset-complete',
    ),
]
