from django.conf import settings


def site(request):
    return {
        'site_name': settings.SITE_NAME,
        'app_download_url': settings.APP_DOWNLOAD_URL,
        'maplibre_version': settings.MAPLIBRE_VERSION,
        'map_style_url': settings.MAP_STYLE_URL,
    }
