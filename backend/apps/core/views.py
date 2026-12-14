from django.conf import settings
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.text import Truncator

from apps.core.icons import DEFAULT_ICON, library_icon_url
from apps.core.services import CategoryService, OfferService, PlaceService, ReviewService


HOME_PLACES_PER_PAGE = 30


def home(request):
    """
    Carte des lieux. Les vues passent par les services, jamais par l'ORM directement.
    La carte lit tous les points via le GeoJSON ; la liste « Tous les lieux » est paginée (?page=).
    """
    lat, lng = settings.MAP_DEFAULT_CENTER
    places = Paginator(PlaceService().list_places(published_only=True), HOME_PLACES_PER_PAGE)
    return render(request, 'core/home.html', {
        'places': places.get_page(request.GET.get('page')),
        'categories': CategoryService().list_for_filters(),
        'offers': OfferService().list_active()[:12],
        'map_lat': lat,
        'map_lng': lng,
        'map_zoom': settings.MAP_DEFAULT_ZOOM,
    })


def place_page(request, slug: str):
    place = PlaceService().get_place_by_slug(slug)
    if place is None:
        raise Http404('Lieu introuvable.')

    links = list(place.category_links.all())
    primary = next((link.category for link in links if link.is_primary), None)
    photos = list(place.photos.all())
    return render(request, 'core/place_detail.html', {
        'place': place,
        'categories': [link.category for link in links],
        'photos': photos,
        # L'aperçu WhatsApp/Facebook exige une adresse complète.
        'og_image': request.build_absolute_uri(photos[0].image.url) if photos else '',
        'reviews': ReviewService().list_published_for_place(place),
        'offers': OfferService().list_active_for_place(place),
        'summary': _place_summary(place, primary),
        'marker_color': primary.color if primary else settings.MAP_DEFAULT_MARKER_COLOR,
        'marker_icon': primary.icon_url if primary else library_icon_url(DEFAULT_ICON),
        'directions_url': (
            'https://www.openstreetmap.org/directions'
            f'?route=%3B{place.latitude}%2C{place.longitude}#map=17/{place.latitude}/{place.longitude}'
        ),
    })


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse('sitemap'))
    # L'adresse de l'admin Django n'est pas listée : en production elle doit rester inconnue.
    lines = ['User-agent: *', 'Disallow: /api/', f'Sitemap: {sitemap_url}']
    return HttpResponse('\n'.join(lines) + '\n', content_type='text/plain')


def _place_summary(place, primary_category) -> str:
    """Texte court pour la balise description et l'aperçu WhatsApp/Facebook."""
    where = ', '.join(part for part in [place.district, place.city] if part)
    parts = [f'{primary_category.name} à {where}.' if primary_category else f'{where}.']
    if place.review_count:
        rating = f'{place.average_rating:.1f}'.replace('.', ',')
        parts.append(f'Noté {rating}/5 sur {place.review_count} avis.')
    if place.description:
        parts.append(Truncator(place.description).chars(150))
    return ' '.join(parts)
