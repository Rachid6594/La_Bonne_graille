"""Supprime les fichiers image quand l'objet qui les porte est supprimé (y compris en cascade)."""

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.core.models import Category, Offer, PlacePhoto, ReviewPhoto


def delete_after_commit(field_file) -> None:
    """Supprime le fichier une fois la transaction validée, pour ne rien perdre en cas d'annulation."""
    name, storage = field_file.name, field_file.storage
    if name:
        transaction.on_commit(lambda: storage.delete(name))


@receiver(post_delete, sender=PlacePhoto)
@receiver(post_delete, sender=ReviewPhoto)
@receiver(post_delete, sender=Category)
@receiver(post_delete, sender=Offer)
def delete_image_file(sender, instance, **kwargs):
    if getattr(instance, 'image', None):
        delete_after_commit(instance.image)
    if sender is Category:
        delete_after_commit(instance.icon_file)
