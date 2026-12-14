import shutil
import tempfile
from io import BytesIO

from django.contrib.gis.geos import Point
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.core.models import Category, Place, PlaceCategory


def make_user(pseudo: str = 'awa', **kwargs) -> User:
    return User.objects.create_user(pseudo, **kwargs)


def make_admin(pseudo: str = 'admin') -> User:
    return User.objects.create_user(pseudo, role=User.Role.SUPER_ADMIN)


def make_place(**kwargs) -> Place:
    data = {
        'name': 'Chez Tantie',
        'location': Point(-1.5197, 12.3714, srid=4326),
        'city': 'Ouagadougou',
        'status': Place.Status.PUBLISHED,
    }
    data.update(kwargs)
    return Place.objects.create(**data)


def make_category(slug: str, **kwargs) -> Category:
    data = {'name': slug.title(), 'slug': slug, 'icon': 'poisson', 'color': '#C45C26'}
    data.update(kwargs)
    return Category.objects.create(**data)


def link(place: Place, category: Category, primary: bool = False) -> PlaceCategory:
    return PlaceCategory.objects.create(place=place, category=category, is_primary=primary)


def image_bytes(fmt: str = 'JPEG', size=(64, 48), mode: str = 'RGB', exif=None) -> bytes:
    output = BytesIO()
    image = Image.new(mode, size, (200, 80, 40) if mode == 'RGB' else None)
    kwargs = {'exif': exif} if exif is not None else {}
    image.save(output, fmt, **kwargs)
    return output.getvalue()


def upload(name: str = 'photo.jpg', content: bytes | None = None, content_type: str = 'image/jpeg'):
    return SimpleUploadedFile(name, content if content is not None else image_bytes(), content_type=content_type)


class TempMediaMixin:
    """Écrit les fichiers envoyés dans un dossier temporaire supprimé après la classe de tests."""

    @classmethod
    def setUpClass(cls):
        cls._media_dir = tempfile.mkdtemp(prefix='graillemap-tests-')
        cls._media_override = override_settings(MEDIA_ROOT=cls._media_dir)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media_dir, ignore_errors=True)


class ApiTestCase(APITestCase):
    """Remet à zéro les compteurs de limitation de débit entre deux tests."""

    def setUp(self):
        super().setUp()
        cache.clear()

    def login(self, user: User) -> User:
        self.client.force_authenticate(user)
        return user
