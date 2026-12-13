from django.shortcuts import render

from apps.core.services import PlaceService


def home(request):
    """Page d'accueil. Passe par le service, jamais par l'ORM directement."""
    service = PlaceService()
    places = service.list_places(published_only=True)
    return render(request, 'core/home.html', {'places': places})
