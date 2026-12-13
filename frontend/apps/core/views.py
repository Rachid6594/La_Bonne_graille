from django.shortcuts import render

from apps.core.services import PlaceService


def home(request):
    """Front Django (templates) — consomme le service, pas l'ORM directement."""
    service = PlaceService()
    places = service.list_places(active_only=True)
    return render(request, 'core/home.html', {'places': places})
