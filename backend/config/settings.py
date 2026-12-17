"""
Réglages Django de GrailleMap (API, admin et site public).

Tout ce qui change entre le poste de dev et la production vient de variables
d'environnement, lues aussi depuis backend/.env (voir backend/.env.example).
Sans .env, DEBUG est désactivé et DJANGO_SECRET_KEY est obligatoire.
"""

import os
import warnings
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env(name: str, default: str = '') -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


def env_list(name: str, default: str = '') -> list[str]:
    return [item.strip() for item in env(name, default).split(',') if item.strip()]


DEBUG = env_bool('DJANGO_DEBUG')

SECRET_KEY = env('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            'DJANGO_SECRET_KEY manquante. En local : copie backend/.env.example en backend/.env.'
        )
    SECRET_KEY = 'dev-only-insecure-key-never-use-in-production'

# Clé des messages entre potes. Vide : elle est dérivée de SECRET_KEY (contrôle graillemap.W003 en production).
# Ne jamais la changer ensuite : les messages déjà envoyés deviendraient illisibles.
MESSAGES_ENCRYPTION_KEY = env('MESSAGES_ENCRYPTION_KEY')

ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1' if DEBUG else '')
CSRF_TRUSTED_ORIGINS = env_list('DJANGO_CSRF_TRUSTED_ORIGINS')
# Adresse de l'admin Django. En production, une adresse difficile à deviner (contrôle graillemap.W002) :
# les robots qui essaient /admin/ tombent sur une 404. Elle n'apparaît pas dans robots.txt.
ADMIN_URL = (env('DJANGO_ADMIN_URL').strip('/') or 'admin') + '/'

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',
    'django.contrib.postgres',
    'django.contrib.gis',
    'rest_framework',
    'rest_framework_simplejwt.token_blacklist',
    'drf_spectacular',
    'corsheaders',
    'apps.accounts',
    'apps.core',
]

AUTH_USER_MODEL = 'accounts.User'

MIDDLEWARE = [
    'apps.core.middleware.HealthCheckMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.csp.ContentSecurityPolicyMiddleware',
    'apps.core.middleware.AdminContentSecurityPolicyMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.template.context_processors.csp',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'apps.core.context_processors.site',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# PostgreSQL + PostGIS uniquement (position des lieux, recherche par distance).
# La base, le rôle et les extensions se créent avec backend/scripts/setup_db.sql (voir le README).
_db_name = env('DB_NAME')
_db_user = env('DB_USER')
_db_password = env('DB_PASSWORD')
if not _db_name or not _db_user or not _db_password:
    raise ImproperlyConfigured(
        'DB_NAME, DB_USER et DB_PASSWORD sont obligatoires. '
        'En local : copie backend/.env.example en backend/.env.'
    )
DATABASES = {
    'default': {
        'ENGINE': 'django.contrib.gis.db.backends.postgis',
        'NAME': _db_name,
        'USER': _db_user,
        'PASSWORD': _db_password,
        'HOST': env('DB_HOST', 'localhost'),
        'PORT': env('DB_PORT', '5432'),
        'CONN_MAX_AGE': 60,
        'CONN_HEALTH_CHECKS': True,
        # La base de test est copiée depuis ce modèle, qui contient déjà PostGIS : le rôle n'a pas
        # besoin d'être superutilisateur pour lancer les tests.
        'TEST': {'TEMPLATE': env('DJANGO_TEST_DB_TEMPLATE', 'template_postgis')},
    },
}

# Sous Windows, GeoDjango utilise les DLL fournies avec PostGIS (voir backend/.env.example).
if env('GDAL_LIBRARY_PATH'):
    GDAL_LIBRARY_PATH = env('GDAL_LIBRARY_PATH')
if env('GEOS_LIBRARY_PATH'):
    GEOS_LIBRARY_PATH = env('GEOS_LIBRARY_PATH')

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Africa/Ouagadougou'
USE_I18N = True
USE_TZ = True

# Fichiers statiques servis par WhiteNoise, fichiers envoyés (photos) dans MEDIA_ROOT.
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']
MEDIA_URL = '/media/'
MEDIA_ROOT = Path(env('DJANGO_MEDIA_ROOT', str(BASE_DIR / 'media')))
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage'
            if DEBUG else 'whitenoise.storage.CompressedManifestStaticFilesStorage'
        ),
    },
}
# staticfiles/ n'existe qu'après collectstatic : inutile de le signaler en développement et en test.
# Pas de filtre par module : Python attribue l'avertissement au code de Django qui charge WhiteNoise.
warnings.filterwarnings('ignore', message='No directory at')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Le backoffice est servi sur le même domaine en production : CORS sert surtout au dev.
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = env_list('DJANGO_CORS_ALLOWED_ORIGINS')

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_PAGINATION_CLASS': 'apps.core.pagination.StandardPagination',
    'EXCEPTION_HANDLER': 'apps.core.exceptions.api_exception_handler',
    'DEFAULT_THROTTLE_CLASSES': ['rest_framework.throttling.ScopedRateThrottle'],
    'DEFAULT_THROTTLE_RATES': {
        'auth': env('THROTTLE_AUTH', '10/min'),
        'contributions': env('THROTTLE_CONTRIBUTIONS', '30/hour'),
        'uploads': env('THROTTLE_UPLOADS', '60/hour'),
        'reports': env('THROTTLE_REPORTS', '20/hour'),
        'messages': env('THROTTLE_MESSAGES', '60/hour'),
        'reactions': env('THROTTLE_REACTIONS', '120/hour'),  # « J'ai faim », « C'est comment, là ? »
    },
    'TEST_REQUEST_DEFAULT_FORMAT': 'json',
    # Nombre de proxys devant Django (1 avec Caddy) : sinon tous les visiteurs ont l'adresse du proxy
    # et partagent les mêmes limites de débit.
    'NUM_PROXIES': int(env('DJANGO_NUM_PROXIES', '0')),
}

# Cache des compteurs de limitation : un dossier partagé par les workers gunicorn en production.
if env('DJANGO_CACHE_DIR'):
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
            'LOCATION': env('DJANGO_CACHE_DIR'),
        },
    }

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=30),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=30),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'API GrailleMap',
    'DESCRIPTION': "API de l'appli mobile, du backoffice et du site public. Voir docs/API.md.",
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    # Version majeure fixée : la page /api/docs/ ne charge pas une nouvelle version majeure sans qu'on le décide.
    'SWAGGER_UI_DIST': 'https://cdn.jsdelivr.net/npm/swagger-ui-dist@5',
    'SWAGGER_UI_FAVICON_HREF': 'https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/favicon-32x32.png',
    'COMPONENT_SPLIT_REQUEST': True,
    'ENUM_NAME_OVERRIDES': {
        'PlaceStatusEnum': 'apps.core.models.Place.Status',
        'ReviewStatusEnum': 'apps.core.models.Review.Status',
        'ReportStatusEnum': 'apps.core.models.Report.Status',
        'ReportReasonEnum': 'apps.core.models.Report.Reason',
        'OfferStatusEnum': 'apps.core.models.Offer.Status',
        'CrowdLevelEnum': 'apps.core.models.CrowdReport.Level',
    },
}

# Connexion Google / Apple : identifiants clients acceptés comme « audience » des jetons.
GOOGLE_CLIENT_IDS = env_list('GOOGLE_CLIENT_IDS')  # clients Android, iOS et web
APPLE_CLIENT_IDS = env_list('APPLE_CLIENT_IDS')  # bundle id iOS et service id

# Emails (réinitialisation du mot de passe)
DEFAULT_FROM_EMAIL = env('DJANGO_DEFAULT_FROM_EMAIL', 'GrailleMap <no-reply@localhost>')
if env('EMAIL_HOST'):
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = env('EMAIL_HOST')
    EMAIL_PORT = int(env('EMAIL_PORT', '587'))
    EMAIL_HOST_USER = env('EMAIL_HOST_USER')
    EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD')
    EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Production derrière un proxy HTTPS (Caddy dans deploy/)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = env_bool('DJANGO_SECURE_SSL_REDIRECT', True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(env('DJANGO_HSTS_SECONDS', '31536000'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool('DJANGO_HSTS_INCLUDE_SUBDOMAINS', False)
    # Choix assumés : pas d'inscription à la liste « preload » des navigateurs, et HTTPS imposé
    # aux sous-domaines seulement si DJANGO_HSTS_INCLUDE_SUBDOMAINS=true.
    SILENCED_SYSTEM_CHECKS = ['security.W021']
    if not SECURE_HSTS_INCLUDE_SUBDOMAINS:
        SILENCED_SYSTEM_CHECKS.append('security.W005')
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': env('DJANGO_LOG_LEVEL', 'INFO')},
}

# Règles métier GrailleMap
MAX_REVIEWS_PER_PLACE = 3  # avis maximum d'un utilisateur sur un même lieu (masqués compris)
MAX_REVIEW_CRITERIA = 8  # notes par critère dans un avis (autant que de critères dans une catégorie)
CROWD_REPORT_HOURS = 2  # « C'est comment, là ? » : une affluence signalée ne compte que deux heures
REVIEW_REPORTS_ALERT_THRESHOLD = 3  # à partir de ce nombre de signalements ouverts, l'avis est « très signalé »
MAX_PHOTOS_PER_PLACE = 10
MAX_PHOTOS_PER_REVIEW = 5
MAX_CATEGORIES_PER_PLACE = 5
# Un lieu doit se trouver dans ce rectangle (longitude min, latitude min, longitude max, latitude max) :
# le Burkina Faso avec une marge. Attrape aussi une latitude et une longitude inversées.
PLACE_BOUNDS = (-5.7, 9.2, 2.6, 15.2)
# Recherche « autour de moi » (mètres)
NEARBY_DEFAULT_RADIUS_M = 3000
NEARBY_MAX_RADIUS_M = 50000
UPLOAD_MAX_BYTES = 8 * 1024 * 1024  # taille maximale d'une image envoyée
IMAGE_MAX_SIDE = 1600  # les images sont redimensionnées à 1600 px de côté maximum

# Site public et carte (outils gratuits : MapLibre + tuiles OpenFreeMap, sans clé API)
SITE_NAME = 'GrailleMap'
PLAY_STORE_URL = env('PLAY_STORE_URL')  # boutons de téléchargement cachés tant que vides
APP_STORE_URL = env('APP_STORE_URL')
MAPLIBRE_VERSION = '6.22.0'
MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty'
MAP_STYLE_DARK_URL = 'https://tiles.openfreemap.org/styles/dark'
MAP_DEFAULT_CENTER = (12.3714, -1.5197)  # Ouagadougou (latitude, longitude)
MAP_DEFAULT_ZOOM = 12
MAP_DEFAULT_MARKER_COLOR = '#C45C26'
# Fonds « Relief » et « Satellite » proposés sur la carte, en plus du plan OpenFreeMap.
# Relief : altitudes Mapzen hébergées par AWS Open Data (gratuites, sans clé).
MAP_TERRAIN_TILES = env(
    'MAP_TERRAIN_TILES', 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png',
)
MAP_TERRAIN_ATTRIBUTION = (
    '<a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md">Relief : Mapzen et autres</a>'
)
# Satellite : Esri World Imagery. Les conditions d'un accès direct aux tuiles ne sont pas claires et
# Esri oriente les sites publics vers ArcGIS Location Platform (compte gratuit, clé API) : actif par
# défaut en développement seulement. En production, renseigner MAP_SATELLITE_TILES après avoir validé
# les conditions (voir docs/DEPLOIEMENT.md). Vide = bouton caché.
MAP_SATELLITE_TILES = env(
    'MAP_SATELLITE_TILES',
    'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}' if DEBUG else '',
)
MAP_SATELLITE_ATTRIBUTION = env(
    'MAP_SATELLITE_ATTRIBUTION', 'Sources : Esri, Maxar, Earthstar Geographics, GIS User Community',
)


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f'{parts.scheme}://{parts.netloc}' if parts.scheme and parts.netloc else ''


# Content Security Policy des pages servies par Django (site public, admin, API navigable).
# Le navigateur n'exécute que les scripts de ce domaine, de MapLibre (version fixée) et ceux qui portent
# le nonce de la page ({{ csp_nonce }}) : un texte injecté dans une page ne peut pas lancer de script.
# Les adresses des tuiles viennent des réglages de la carte. Le backoffice a sa propre politique (deploy/Caddyfile).
# En développement, la politique est seulement signalée dans la console (DJANGO_CSP_REPORT_ONLY) : les pages
# d'erreur de Django contiennent des scripts sans nonce.
MAPLIBRE_CDN = f'https://unpkg.com/maplibre-gl@{MAPLIBRE_VERSION}/'
MAP_ORIGINS = sorted({
    origin for origin in map(_origin, (MAP_STYLE_URL, MAP_STYLE_DARK_URL, MAP_TERRAIN_TILES, MAP_SATELLITE_TILES)) if origin
})
CSP_POLICY = {
    'default-src': [CSP.SELF],
    'script-src': [CSP.SELF, CSP.NONCE, MAPLIBRE_CDN],
    # Google Fonts (Outfit + Bagel Fat One, alignés sur l'app mobile).
    'style-src': [CSP.SELF, MAPLIBRE_CDN, 'https://fonts.googleapis.com'],
    # Attributs style : couleur des catégories dans les templates, position des éléments de MapLibre.
    'style-src-attr': [CSP.UNSAFE_INLINE],
    'img-src': [CSP.SELF, 'data:', 'blob:', *MAP_ORIGINS],
    'connect-src': [CSP.SELF, *MAP_ORIGINS],
    # MapLibre 6 lance son worker depuis le même CDN que la bibliothèque.
    'worker-src': [CSP.SELF, 'blob:', MAPLIBRE_CDN],
    'font-src': [CSP.SELF, 'https://fonts.gstatic.com'],
    'object-src': [CSP.NONE],
    'base-uri': [CSP.SELF],
    'form-action': [CSP.SELF],
    'frame-ancestors': [CSP.NONE],
}
if not DEBUG:
    CSP_POLICY['upgrade-insecure-requests'] = True
CSP_REPORT_ONLY = env_bool('DJANGO_CSP_REPORT_ONLY', DEBUG)
if CSP_REPORT_ONLY:
    SECURE_CSP_REPORT_ONLY = CSP_POLICY
else:
    SECURE_CSP = CSP_POLICY
