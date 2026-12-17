"""Chiffrement au repos des messages (Fernet). Pas du bout-en-bout : le serveur peut déchiffrer."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

_PREFIX = 'enc:v1:'


def _fernet() -> Fernet:
    raw = (getattr(settings, 'MESSAGES_ENCRYPTION_KEY', None) or settings.SECRET_KEY or '').encode()
    digest = hashlib.sha256(raw).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_message_text(plain: str) -> str:
    plain = plain or ''
    if not plain:
        return ''
    if plain.startswith(_PREFIX):
        return plain
    return _PREFIX + _fernet().encrypt(plain.encode('utf-8')).decode('ascii')


def decrypt_message_text(stored: str) -> str:
    stored = stored or ''
    if not stored:
        return ''
    if not stored.startswith(_PREFIX):
        # Anciens messages en clair (avant chiffrement).
        return stored
    try:
        return _fernet().decrypt(stored[len(_PREFIX):].encode('ascii')).decode('utf-8')
    except (InvalidToken, ValueError):
        return ''


def is_encrypted(stored: str) -> bool:
    return bool(stored) and stored.startswith(_PREFIX)
