from django.contrib.auth.views import PasswordResetCompleteView, PasswordResetConfirmView
from django.urls import reverse_lazy

from apps.accounts.services import AccountService


class PasswordResetConfirmWebView(PasswordResetConfirmView):
    """Page ouverte depuis le lien reçu par email : choix du nouveau mot de passe."""

    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('accounts:password-reset-complete')

    def form_valid(self, form):
        response = super().form_valid(form)
        # Déconnecte les appareils encore connectés avec l'ancien mot de passe.
        AccountService.revoke_all_tokens(form.user)
        return response


class PasswordResetCompleteWebView(PasswordResetCompleteView):
    template_name = 'accounts/password_reset_complete.html'
