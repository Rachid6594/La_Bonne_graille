import logging
from functools import cache

from django.conf import settings
from django.db import connection
from django.http import JsonResponse

logger = logging.getLogger(__name__)

# Tuiles du fond de carte du formulaire des lieux dans l'admin Django (ol.source.OSM d'OpenLayers).
OSM_TILES = 'https://tile.openstreetmap.org'


@cache
def admin_csp_policy() -> dict:
    """CSP du site, plus OpenLayers (carte du formulaire des lieux), à la version que charge Django."""
    from django.contrib.gis.forms.widgets import OpenLayersWidget

    media = OpenLayersWidget.Media
    external = [url for url in (*media.js, *media.css['all']) if url.startswith('https://')]
    folders = {url.rsplit('/', 1)[0] + '/' for url in external}
    # Un dossier suffit quand il contient les autres (ol@v10.9.0/ contient ol@v10.9.0/dist/).
    openlayers = sorted(f for f in folders if not any(f != other and f.startswith(other) for other in folders))
    policy = settings.CSP_POLICY
    return {
        **policy,
        'script-src': [*policy['script-src'], *openlayers],
        'style-src': [*policy['style-src'], *openlayers],
        'img-src': [*policy['img-src'], OSM_TILES],
    }


class AdminContentSecurityPolicyMiddleware:
    """
    Donne aux pages de l'admin Django une CSP qui accepte la carte OpenLayers. À placer après
    ContentSecurityPolicyMiddleware, qui lit la politique choisie ici en fin de requête.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.prefix = '/' + settings.ADMIN_URL

    def __call__(self, request):
        response = self.get_response(request)
        if request.path_info.startswith(self.prefix):
            attribute = '_csp_ro_config' if settings.CSP_REPORT_ONLY else '_csp_config'
            if not hasattr(response, attribute):
                setattr(response, attribute, admin_csp_policy())
        return response


class HealthCheckMiddleware:
    """
    Répond à GET /api/health/ pour Docker, Coolify et l'appli mobile : 200 si la base répond, 503 sinon.
    Placé tout en haut : la sonde interroge le conteneur en HTTP avec l'hôte 127.0.0.1, que la redirection
    HTTPS et ALLOWED_HOSTS refuseraient. La réponse ne dit rien de plus sur le serveur.
    """

    path = '/api/health/'

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info != self.path or request.method not in {'GET', 'HEAD'}:
            return self.get_response(request)
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
        except Exception:
            logger.exception('Santé : la base ne répond pas.')
            response = JsonResponse({'status': 'error'}, status=503)
        else:
            response = JsonResponse({'status': 'ok'})
        response['Cache-Control'] = 'no-store'
        return response
