from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase

from apps.core.models import Category, Place, Report, Review


class SeedDemoTests(TestCase):
    def test_fills_an_empty_database_once(self):
        call_command('seed_demo', stdout=StringIO())

        self.assertEqual(Category.objects.count(), 6)
        self.assertEqual(Place.objects.filter(status=Place.Status.PUBLISHED).count(), 9)
        self.assertEqual(Place.objects.filter(status=Place.Status.PENDING).count(), 1)
        self.assertTrue(Review.objects.exists())
        self.assertEqual(Report.objects.filter(status=Report.Status.OPEN).count(), 1)
        with self.assertRaises(CommandError):
            call_command('seed_demo', stdout=StringIO())
