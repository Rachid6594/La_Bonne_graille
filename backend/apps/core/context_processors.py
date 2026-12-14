from django.conf import settings


def site(request):
    return {
        'site_name': settings.SITE_NAME,
        'play_store_url': settings.PLAY_STORE_URL,
        'app_store_url': settings.APP_STORE_URL,
        'has_app_links': bool(settings.PLAY_STORE_URL or settings.APP_STORE_URL),
        'maplibre_version': settings.MAPLIBRE_VERSION,
        'map_style_url': settings.MAP_STYLE_URL,
        # Lu par static/js/map.js (balise <script id="map-config"> de templates/_maplibre.html).
        'map_config': {
            'styleUrl': settings.MAP_STYLE_URL,
            'darkStyleUrl': settings.MAP_STYLE_DARK_URL,
            'terrainTiles': settings.MAP_TERRAIN_TILES,
            'terrainAttribution': settings.MAP_TERRAIN_ATTRIBUTION,
            'satelliteTiles': settings.MAP_SATELLITE_TILES,
            'satelliteAttribution': settings.MAP_SATELLITE_ATTRIBUTION,
        },
    }
