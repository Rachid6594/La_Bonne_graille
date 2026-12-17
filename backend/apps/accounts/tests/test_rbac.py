from unittest import mock

from django.test import TestCase

from apps.accounts import rbac
from apps.accounts.models import Permission, Role, User
from apps.accounts.rbac import (
    RESOURCE_CODES,
    ACTION_CODES,
    can_access_backoffice,
    clear_rbac_cache,
    permission_codes,
    permissions_for_role,
    set_role_permissions,
    sync_rbac_catalog,
    user_has_perm,
)
from apps.core.tests.helpers import make_admin, make_user


class RbacMatrixTests(TestCase):
    def test_super_admin_has_all_crud(self):
        clear_rbac_cache()
        perms = permissions_for_role(User.Role.SUPER_ADMIN)
        self.assertIn(('place', 'delete'), perms)
        self.assertIn(('user', 'update'), perms)
        self.assertIn(('offer', 'read'), perms)
        self.assertEqual(len(perms), len(RESOURCE_CODES) * len(ACTION_CODES))

    def test_user_has_limited_mobile_perms(self):
        clear_rbac_cache()
        perms = permissions_for_role(User.Role.USER)
        self.assertIn(('place', 'create'), perms)
        self.assertIn(('place', 'read'), perms)
        self.assertNotIn(('place', 'delete'), perms)
        self.assertNotIn(('user', 'delete'), perms)
        self.assertIn(('report', 'create'), perms)
        self.assertIn(('friend', 'create'), perms)
        self.assertIn(('friend', 'read'), perms)

    def test_can_assign_and_revoke(self):
        clear_rbac_cache()
        codes = permission_codes(User.Role.USER)
        self.assertNotIn('offer.read', codes)
        updated = set_role_permissions(User.Role.USER, [*codes, 'offer.read'])
        self.assertIn('offer.read', updated)
        revoked = set_role_permissions(User.Role.USER, codes)
        self.assertNotIn('offer.read', revoked)


class RbacUserTests(TestCase):
    def test_helpers_respect_role(self):
        clear_rbac_cache()
        user = make_user('awa')
        admin = make_admin('chef')

        self.assertTrue(user_has_perm(user, 'place', 'create'))
        self.assertFalse(user_has_perm(user, 'place', 'delete'))
        self.assertFalse(can_access_backoffice(user))

        self.assertTrue(user_has_perm(admin, 'place', 'delete'))
        self.assertTrue(can_access_backoffice(admin))
        self.assertTrue(admin.is_staff)
        self.assertIn('place.read', permission_codes(admin.role))


class RbacSyncTests(TestCase):
    def setUp(self):
        # La base revient en arrière après chaque test, pas le cache des droits.
        clear_rbac_cache()
        self.addCleanup(clear_rbac_cache)

    def test_a_revoked_default_permission_does_not_come_back(self):
        codes = [code for code in permission_codes(User.Role.USER) if code != 'review.create']
        set_role_permissions(User.Role.USER, codes)

        sync_rbac_catalog()

        self.assertNotIn('review.create', permission_codes(User.Role.USER))

    def test_a_new_catalog_permission_reaches_existing_roles(self):
        Permission.objects.filter(code='friend.create').delete()

        sync_rbac_catalog()

        self.assertIn('friend.create', permission_codes(User.Role.USER))

    def test_another_worker_sees_the_change_after_the_cache_delay(self):
        self.assertIn('review.create', permission_codes(User.Role.USER))
        # Modification faite par un autre processus : aucun signal reçu ici.
        Role.permissions.through.objects.filter(
            role__code=User.Role.USER, permission__code='review.create',
        )._raw_delete('default')

        self.assertIn('review.create', permission_codes(User.Role.USER))
        with mock.patch.object(rbac, 'MATRIX_CACHE_SECONDS', -1):
            self.assertNotIn('review.create', permission_codes(User.Role.USER))
