from io import BytesIO

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings
from PIL import Image

from apps.core.images import process_image
from apps.core.tests.helpers import image_bytes, upload


def open_result(content) -> Image.Image:
    return Image.open(BytesIO(content.read()))


class ProcessImageTests(SimpleTestCase):
    def test_large_image_is_reduced_and_saved_as_jpeg(self):
        result = open_result(process_image(upload(content=image_bytes('PNG', size=(3000, 1500))), max_side=1600))

        self.assertEqual(result.format, 'JPEG')
        self.assertEqual(result.size, (1600, 800))

    def test_gps_and_other_metadata_are_removed(self):
        exif = Image.Exif()
        exif[0x010F] = 'Marque du téléphone'  # Make
        exif[0x8825] = {1: 'N', 2: (12.0, 22.0, 17.0)}  # GPSInfo

        result = open_result(process_image(upload(content=image_bytes('JPEG', exif=exif))))

        self.assertEqual(dict(result.getexif()), {})

    def test_orientation_is_applied(self):
        exif = Image.Exif()
        exif[0x0112] = 6  # rotation de 90 degrés

        result = open_result(process_image(upload(content=image_bytes('JPEG', size=(60, 40), exif=exif))))

        self.assertEqual(result.size, (40, 60))

    def test_transparency_becomes_white(self):
        result = open_result(process_image(upload(content=image_bytes('PNG', mode='RGBA'))))

        self.assertEqual(result.mode, 'RGB')
        self.assertEqual(result.getpixel((0, 0)), (255, 255, 255))

    def test_refuses_other_formats_and_non_images(self):
        with self.assertRaises(ValidationError):
            process_image(upload(content=image_bytes('GIF')))
        with self.assertRaises(ValidationError):
            process_image(upload(content=b'%PDF-1.4'))

    @override_settings(UPLOAD_MAX_BYTES=10)
    def test_refuses_heavy_files(self):
        with self.assertRaisesMessage(ValidationError, 'trop lourde'):
            process_image(upload())
