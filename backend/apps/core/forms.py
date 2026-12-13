from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile

from apps.core.images import process_image
from apps.core.signals import delete_after_commit
from apps.core.svg import clean_svg


class ProcessedImageForm(forms.ModelForm):
    """
    Formulaire d'admin : une image envoyée passe par le même traitement que dans l'API
    (réduction, JPEG, suppression des métadonnées EXIF dont la position GPS).
    """

    image_field = 'image'
    image_max_side: int | None = None

    def clean(self):
        cleaned = super().clean()
        uploaded = cleaned.get(self.image_field)
        if isinstance(uploaded, UploadedFile):
            try:
                cleaned[self.image_field] = process_image(uploaded, self.image_max_side)
            except ValidationError as exc:
                self.add_error(self.image_field, exc)
        return cleaned

    def save(self, commit=True):
        # Image remplacée ou effacée : l'ancien fichier part une fois l'enregistrement validé.
        old = self.initial.get(self.image_field)
        if old and self.image_field in self.changed_data:
            delete_after_commit(old)
        return super().save(commit)


class CategoryForm(ProcessedImageForm):
    """Image de l'accueil traitée comme les autres ; icône SVG nettoyée (scripts retirés)."""

    def clean_icon_file(self):
        uploaded = self.cleaned_data.get('icon_file')
        if isinstance(uploaded, UploadedFile):
            return clean_svg(uploaded)
        return uploaded

    def save(self, commit=True):
        old = self.initial.get('icon_file')
        if old and 'icon_file' in self.changed_data:
            delete_after_commit(old)
        return super().save(commit)
