from decimal import Decimal

from django.template import Context, Template
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.core.models import Review
from apps.core.templatetags.graillemap import calebasses, rating_word
from apps.core.tests.helpers import make_place, make_user


class RatingWordTests(SimpleTestCase):
    def test_each_level_has_its_word(self):
        self.assertEqual(
            [rating_word(n) for n in range(1, 6)],
            ['À éviter', 'Bof', 'Correct', 'Très bon', 'Ça graille\u00a0!'],
        )

    def test_average_is_rounded_to_nearest_level(self):
        self.assertEqual(rating_word(4.5), 'Ça graille\u00a0!')
        self.assertEqual(rating_word(Decimal('3.4')), 'Correct')
        self.assertEqual(rating_word('2.6'), 'Correct')

    def test_out_of_range_values_stay_within_the_scale(self):
        self.assertEqual(rating_word(0), 'À éviter')
        self.assertEqual(rating_word(7), 'Ça graille\u00a0!')
        self.assertEqual(rating_word(None), '')


class CalebassesTagTests(SimpleTestCase):
    def test_fills_up_to_the_rounded_rating(self):
        self.assertEqual(calebasses(3.6)['icons'], [True, True, True, True, False])
        self.assertEqual(calebasses(None)['icons'], [False] * 5)

    def test_label_reads_the_rating(self):
        self.assertEqual(calebasses(4.5)['label'], '4,5 sur 5')
        self.assertEqual(calebasses(5)['label'], '5 sur 5')

    def test_renders_five_calebasses(self):
        html = Template('{% load graillemap %}{% calebasses 2 %}').render(Context())
        self.assertEqual(html.count('class="calebasse"'), 2)
        self.assertEqual(html.count('calebasse calebasse-vide'), 3)
        self.assertIn('aria-label="2 sur 5"', html)


class PlacePageRatingTests(TestCase):
    def test_place_page_shows_the_rating_word(self):
        place = make_place()
        Review.objects.create(place=place, author=make_user('note'), rating=4, comment='Bon.')
        response = self.client.get(reverse('core:place-page', args=[place.slug]))
        self.assertContains(response, 'Très bon', count=2)
        self.assertContains(response, 'aria-label="4 sur 5"')
