"""RBAC : catalogue + rôles en base, avec un cache mémoire de quelques secondes.

Le seed initial (et `sync_rbac`) crée les permissions CRUD et les rôles système.
Ensuite on attribue / retire via le backoffice ; les vues lisent toujours la base.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Iterable

from django.db.models.signals import m2m_changed, post_delete, post_save

if TYPE_CHECKING:
    from apps.accounts.models import User

# Catalogue métier (source pour le seed ; la vérité runtime est en BD).
RESOURCES: tuple[tuple[str, str], ...] = (
    ('place', 'Lieux'),
    ('review', 'Avis'),
    ('report', 'Signalements'),
    ('category', 'Catégories'),
    ('offer', 'Bons plans'),
    ('user', 'Utilisateurs'),
    ('favorite', 'Favoris'),
    ('friend', 'Potes'),
)
ACTIONS: tuple[tuple[str, str], ...] = (
    ('create', 'Créer'),
    ('read', 'Voir'),
    ('update', 'Modifier'),
    ('delete', 'Supprimer'),
)

RESOURCE_CODES = tuple(code for code, _ in RESOURCES)
ACTION_CODES = tuple(code for code, _ in ACTIONS)

Perm = tuple[str, str]  # (resource, action)

DEFAULT_ROLE_PERMISSIONS: dict[str, frozenset[Perm]] = {
    'USER': frozenset({
        ('category', 'read'),
        ('place', 'create'),
        ('place', 'read'),
        ('review', 'create'),
        ('review', 'read'),
        ('favorite', 'create'),
        ('favorite', 'read'),
        ('favorite', 'update'),
        ('favorite', 'delete'),
        ('friend', 'create'),
        ('friend', 'read'),
        ('friend', 'update'),
        ('friend', 'delete'),
        ('report', 'create'),
        ('user', 'read'),
        ('user', 'update'),
    }),
    'SUPER_ADMIN': frozenset(
        (resource, action) for resource, _ in RESOURCES for action, _ in ACTIONS
    ),
}

ROLE_LABELS = {
    'USER': 'Utilisateur',
    'SUPER_ADMIN': 'Super Admin',
}

# Cache : code rôle → frozenset[(resource, action)]
# Les signaux ne vident que le cache du processus qui modifie un rôle. La durée limite fait passer un droit
# retiré chez les autres workers gunicorn sans les redémarrer.
MATRIX_CACHE_SECONDS = 15
_matrix_cache: dict[str, frozenset[Perm]] | None = None
_matrix_loaded_at = 0.0


def clear_rbac_cache(**_kwargs) -> None:
    global _matrix_cache
    _matrix_cache = None


def _load_matrix() -> dict[str, frozenset[Perm]]:
    from apps.accounts.models import Role

    matrix: dict[str, frozenset[Perm]] = {}
    for role in Role.objects.prefetch_related('permissions').all():
        matrix[role.code] = frozenset(
            (perm.resource, perm.action) for perm in role.permissions.all()
        )
    return matrix


def _matrix() -> dict[str, frozenset[Perm]]:
    global _matrix_cache, _matrix_loaded_at
    if _matrix_cache is None or time.monotonic() - _matrix_loaded_at > MATRIX_CACHE_SECONDS:
        _matrix_loaded_at = time.monotonic()
        try:
            _matrix_cache = _load_matrix()
        except Exception:
            # Migrations / tests sans tables : repli sur le seed code.
            _matrix_cache = {code: set_ for code, set_ in DEFAULT_ROLE_PERMISSIONS.items()}
        if not _matrix_cache:
            _matrix_cache = {code: set_ for code, set_ in DEFAULT_ROLE_PERMISSIONS.items()}
    return _matrix_cache


def permissions_for_role(role: str) -> frozenset[Perm]:
    return _matrix().get(role, frozenset())


def permission_codes(role: str) -> list[str]:
    """Liste sérialisable : ['place.create', 'place.read', ...]."""
    return sorted(f'{resource}.{action}' for resource, action in permissions_for_role(role))


def catalog_payload() -> dict:
    return {
        'resources': [{'code': code, 'label': label} for code, label in RESOURCES],
        'actions': [{'code': code, 'label': label} for code, label in ACTIONS],
    }


def user_has_perm(user: User | None, resource: str, action: str) -> bool:
    if user is None or not getattr(user, 'is_authenticated', False) or not user.is_active:
        return False
    return (resource, action) in permissions_for_role(user.role)


def is_super_admin(user: User | None) -> bool:
    from apps.accounts.models import User as UserModel

    return bool(
        user
        and getattr(user, 'is_authenticated', False)
        and user.is_active
        and user.role == UserModel.Role.SUPER_ADMIN
    )


def can_access_backoffice(user: User | None) -> bool:
    """Accès backoffice : droits au-delà du périmètre mobile USER."""
    if user is None or not getattr(user, 'is_authenticated', False) or not user.is_active:
        return False
    return bool(permissions_for_role(user.role) - permissions_for_role('USER'))


def has_any_perm(user: User | None, pairs: Iterable[Perm]) -> bool:
    return any(user_has_perm(user, resource, action) for resource, action in pairs)


def sync_rbac_catalog(*, reset_assignments: bool = False) -> dict[str, int]:
    """Crée le catalogue + rôles système. N'écrase les attributions que si reset_assignments."""
    from apps.accounts.models import Permission, Role

    clear_rbac_cache()
    new_codes: set[str] = set()
    for resource, resource_label in RESOURCES:
        for action, action_label in ACTIONS:
            code = f'{resource}.{action}'
            _, created = Permission.objects.update_or_create(
                code=code,
                defaults={
                    'resource': resource,
                    'action': action,
                    'label': f'{resource_label} : {action_label.lower()}',
                },
            )
            if created:
                new_codes.add(code)

    all_perms = {p.code: p for p in Permission.objects.all()}
    role_count = 0
    for code, label in ROLE_LABELS.items():
        role, created = Role.objects.update_or_create(
            code=code,
            defaults={'label': label, 'is_system': True},
        )
        if created:
            role_count += 1
        wanted = DEFAULT_ROLE_PERMISSIONS.get(code, frozenset())
        default_perms = [
            all_perms[f'{resource}.{action}']
            for resource, action in wanted
            if f'{resource}.{action}' in all_perms
        ]
        if created or reset_assignments:
            role.permissions.set(default_perms)
        else:
            # Seulement les permissions qui viennent d'entrer au catalogue (ex. friend.*) : un droit retiré
            # à la main dans le backoffice ne revient pas au déploiement suivant.
            role.permissions.add(*(perm for perm in default_perms if perm.code in new_codes))
            if code == 'SUPER_ADMIN':
                role.permissions.add(*all_perms.values())

    clear_rbac_cache()
    return {'permissions_created': len(new_codes), 'roles_created': role_count}


def set_role_permissions(role_code: str, codes: Iterable[str]) -> list[str]:
    """Remplace les permissions d'un rôle. Retourne la liste finale triée."""
    from apps.accounts.models import Permission, Role
    from apps.core.exceptions import DomainError

    try:
        role = Role.objects.get(code=role_code)
    except Role.DoesNotExist as exc:
        raise DomainError('Rôle introuvable.', field='code') from exc

    wanted = sorted({code.strip() for code in codes if code and code.strip()})
    unknown = [code for code in wanted if not Permission.objects.filter(code=code).exists()]
    if unknown:
        raise DomainError(f'Permission inconnue : {", ".join(unknown)}.', field='permissions')

    role.permissions.set(Permission.objects.filter(code__in=wanted))
    clear_rbac_cache()
    return permission_codes(role.code)


def connect_rbac_signals() -> None:
    from apps.accounts.models import Permission, Role

    post_save.connect(clear_rbac_cache, sender=Role)
    post_delete.connect(clear_rbac_cache, sender=Role)
    post_save.connect(clear_rbac_cache, sender=Permission)
    post_delete.connect(clear_rbac_cache, sender=Permission)
    m2m_changed.connect(clear_rbac_cache, sender=Role.permissions.through)


# Compat : anciens imports
ROLE_PERMISSIONS = DEFAULT_ROLE_PERMISSIONS
