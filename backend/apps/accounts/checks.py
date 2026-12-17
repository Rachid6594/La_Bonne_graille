from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def email_configured(app_configs, **kwargs):
    """En production, le lien « mot de passe oublié » doit partir par un vrai serveur SMTP."""
    if settings.EMAIL_BACKEND.endswith('console.EmailBackend'):
        return [Warning(
            "Aucun serveur d'envoi d'emails : les liens « mot de passe oublié » ne partiront pas.",
            hint='Renseigner EMAIL_HOST, EMAIL_HOST_USER et EMAIL_HOST_PASSWORD (voir deploy/env.production.example).',
            id='graillemap.W001',
        )]
    return []


@register(Tags.security, deploy=True)
def admin_url_not_default(app_configs, **kwargs):
    """En production, l'admin Django ne doit pas être à l'adresse que tous les robots essaient."""
    if settings.ADMIN_URL == 'admin/':
        return [Warning(
            "L'admin Django est à l'adresse par défaut /admin/, essayée en premier par les robots.",
            hint=(
                'Renseigner DJANGO_ADMIN_URL avec une adresse difficile à deviner, par exemple le résultat de '
                'python -c "import secrets; print(\'gestion-\' + secrets.token_hex(6))".'
            ),
            id='graillemap.W002',
        )]
    return []


@register(Tags.security, deploy=True)
def messages_key_configured(app_configs, **kwargs):
    """Sans clé à eux, les messages entre potes deviennent illisibles le jour où DJANGO_SECRET_KEY change."""
    if not settings.MESSAGES_ENCRYPTION_KEY:
        return [Warning(
            'Les messages entre potes sont chiffrés avec DJANGO_SECRET_KEY : la changer les rendrait illisibles.',
            hint=(
                'Renseigner MESSAGES_ENCRYPTION_KEY avec le résultat de '
                'python -c "import secrets; print(secrets.token_urlsafe(50))", puis ne plus la changer.'
            ),
            id='graillemap.W003',
        )]
    return []
