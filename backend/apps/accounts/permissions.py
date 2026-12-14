from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.accounts.rbac import can_access_backoffice, user_has_perm


class IsStaffBackoffice(BasePermission):
    """Accès au backoffice : compte actif avec au moins une permission staff."""

    message = "Cet espace est réservé à l'équipe GrailleMap."

    def has_permission(self, request, view) -> bool:
        return can_access_backoffice(request.user)


# Alias de compatibilité (anciens imports IsAdminRole).
IsAdminRole = IsStaffBackoffice


class HasPermission(BasePermission):
    """Exige une permission CRUD `(resource, action)` pour la vue.

    Usage :
        permission_classes = [HasPermission]
        required_permission = ('place', 'read')

    Ou selon la méthode HTTP :
        required_permissions = {
            'GET': ('place', 'read'),
            'POST': ('place', 'create'),
            'PATCH': ('place', 'update'),
            'DELETE': ('place', 'delete'),
        }
    """

    message = 'Ton rôle ne permet pas cette action.'

    def has_permission(self, request, view) -> bool:
        user = request.user
        mapping = getattr(view, 'required_permissions', None)
        if mapping:
            pair = mapping.get(request.method) or mapping.get(request.method.upper())
            if pair is None and request.method in SAFE_METHODS:
                pair = mapping.get('GET')
            if pair is None:
                return False
            resource, action = pair
            return user_has_perm(user, resource, action)

        pair = getattr(view, 'required_permission', None)
        if pair is None:
            return False
        resource, action = pair
        return user_has_perm(user, resource, action)
