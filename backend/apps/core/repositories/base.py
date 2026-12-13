from abc import ABC, abstractmethod
from typing import Generic, TypeVar
from uuid import UUID

from django.db import models

ModelT = TypeVar('ModelT', bound=models.Model)


class BaseRepository(ABC, Generic[ModelT]):
    """Contrat commun pour les repositories (accès données uniquement)."""

    @property
    @abstractmethod
    def model(self) -> type[ModelT]:
        raise NotImplementedError

    def get_by_id(self, pk: UUID | str) -> ModelT | None:
        return self.model.objects.filter(pk=pk).first()

    def list_all(self):
        return self.model.objects.all()

    def create(self, **kwargs) -> ModelT:
        return self.model.objects.create(**kwargs)

    def update(self, instance: ModelT, **kwargs) -> ModelT:
        if not kwargs:
            return instance
        for key, value in kwargs.items():
            setattr(instance, key, value)
        fields = list(kwargs)
        # Les champs auto_now (updated_at) ne sont enregistrés que s'ils figurent dans update_fields.
        fields += [
            field.name for field in instance._meta.concrete_fields
            if getattr(field, 'auto_now', False) and field.name not in fields
        ]
        instance.save(update_fields=fields)
        return instance

    def delete(self, instance: ModelT) -> None:
        instance.delete()

    def by_ids(self, ids):
        return self.model.objects.filter(pk__in=ids)

    def delete_many(self, ids) -> int:
        """Supprime d'un coup ; les signaux post_delete partent pour chaque objet, cascades comprises."""
        return self.by_ids(ids).delete()[1].get(self.model._meta.label, 0)
