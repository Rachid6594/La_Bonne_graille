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
        for key, value in kwargs.items():
            setattr(instance, key, value)
        instance.save(update_fields=list(kwargs.keys()) or None)
        return instance

    def delete(self, instance: ModelT) -> None:
        instance.delete()
