from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.accounts.models import User
from apps.accounts.rbac import connect_rbac_signals
from apps.core.signals import delete_after_commit

connect_rbac_signals()


@receiver(post_delete, sender=User)
def delete_avatar_file(sender, instance, **kwargs):
    delete_after_commit(instance.avatar)
