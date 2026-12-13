"""
Vérification des jetons d'identité (ID tokens) Google et Apple.

L'appli mobile obtient le jeton avec le SDK Google ou « Sign in with Apple »
et l'envoie à l'API. On vérifie ici sa signature (clés publiques du
fournisseur), son émetteur, son audience (nos identifiants clients) et son
expiration. Aucun service payant : uniquement les clés publiques des fournisseurs.
"""

from functools import lru_cache

import jwt
from django.conf import settings

PROVIDERS = {
    'GOOGLE': {
        'jwks_url': 'https://www.googleapis.com/oauth2/v3/certs',
        'issuers': ['accounts.google.com', 'https://accounts.google.com'],
        'audiences_setting': 'GOOGLE_CLIENT_IDS',
    },
    'APPLE': {
        'jwks_url': 'https://appleid.apple.com/auth/keys',
        'issuers': ['https://appleid.apple.com'],
        'audiences_setting': 'APPLE_CLIENT_IDS',
    },
}


class InvalidIdToken(Exception):
    pass


@lru_cache(maxsize=None)
def _jwks_client(url: str) -> jwt.PyJWKClient:
    # PyJWKClient garde les clés en cache et les recharge quand un nouvel identifiant de clé apparaît.
    return jwt.PyJWKClient(url, cache_keys=True, lifespan=3600, timeout=10)


def verify_id_token(provider: str, token: str) -> dict:
    """Renvoie les « claims » du jeton s'il est valide, lève InvalidIdToken sinon."""
    config = PROVIDERS.get(provider)
    if config is None:
        raise InvalidIdToken('Fournisseur inconnu.')
    audiences = getattr(settings, config['audiences_setting'])
    if not audiences:
        raise InvalidIdToken(f'Connexion {provider.title()} non configurée sur le serveur.')

    try:
        signing_key = _jwks_client(config['jwks_url']).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=['RS256'],
            audience=audiences,
            issuer=config['issuers'],
            options={'require': ['exp', 'iat', 'iss', 'aud', 'sub']},
        )
    except (jwt.PyJWTError, jwt.PyJWKClientError) as exc:
        raise InvalidIdToken('Jeton de connexion invalide ou expiré.') from exc
    return claims
