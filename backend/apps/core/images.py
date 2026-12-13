"""
Traitement des images envoyées (photos de lieux, d'avis, de catégories, avatars).

Chaque image est vérifiée, tournée selon son orientation EXIF, réduite et
réenregistrée en JPEG. Le réenregistrement supprime les métadonnées, dont la
position GPS que les téléphones ajoutent aux photos.
"""

from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

# Au-delà de 2 x ce nombre de pixels, Pillow refuse l'image (protection contre les « bombes »).
Image.MAX_IMAGE_PIXELS = 40_000_000

ALLOWED_FORMATS = {'JPEG', 'PNG', 'WEBP'}


def process_image(uploaded, max_side: int | None = None) -> ContentFile:
    max_side = max_side or settings.IMAGE_MAX_SIDE
    if uploaded.size > settings.UPLOAD_MAX_BYTES:
        limit_mb = settings.UPLOAD_MAX_BYTES // (1024 * 1024)
        raise ValidationError(f'Image trop lourde ({limit_mb} Mo maximum).')

    try:
        with Image.open(uploaded) as source:
            if source.format not in ALLOWED_FORMATS:
                raise ValidationError('Formats acceptés : JPEG, PNG ou WebP.')
            source.load()
            image = ImageOps.exif_transpose(source)
            image = _to_rgb(image)
            image.thumbnail((max_side, max_side))
            output = BytesIO()
            image.save(output, 'JPEG', quality=82, optimize=True, progressive=True)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise ValidationError("Ce fichier n'est pas une image valide.") from exc

    return ContentFile(output.getvalue(), name='image.jpg')


def _to_rgb(image: Image.Image) -> Image.Image:
    if image.mode == 'RGB':
        return image
    if image.mode in {'RGBA', 'LA', 'P'}:
        rgba = image.convert('RGBA')
        background = Image.new('RGB', rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel('A'))
        return background
    return image.convert('RGB')
