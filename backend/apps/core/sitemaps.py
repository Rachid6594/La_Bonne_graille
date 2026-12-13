from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.core.services import PlaceService


class HomeSitemap(Sitemap):
    changefreq = 'daily'
    priority = 1.0

    def items(self):
        return ['core:home']

    def location(self, item):
        return reverse(item)


class PlaceSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return PlaceService().list_places(published_only=True)

    def lastmod(self, place):
        return place.updated_at


SITEMAPS = {'accueil': HomeSitemap, 'lieux': PlaceSitemap}
