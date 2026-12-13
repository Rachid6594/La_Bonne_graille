from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.utils.csp import CSP
from django.views.decorators.csp import csp_override, csp_report_only_override
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerSplitView

from apps.core.sitemaps import SITEMAPS

# La page /api/docs/ charge Swagger UI depuis jsDelivr et lui laisse ses styles en ligne. Son script de
# démarrage est servi à part (SpectacularSwaggerSplitView) : aucun script en ligne, même ici.
SWAGGER_CDN = 'https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/'
api_docs_csp = csp_report_only_override if settings.CSP_REPORT_ONLY else csp_override
api_docs = api_docs_csp({
    **settings.CSP_POLICY,
    'script-src': [CSP.SELF, SWAGGER_CDN],
    'style-src': [CSP.SELF, SWAGGER_CDN, CSP.UNSAFE_INLINE],
    'img-src': [CSP.SELF, 'data:', SWAGGER_CDN],
})(SpectacularSwaggerSplitView.as_view(url_name='api-schema'))

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path('sitemap.xml', sitemap, {'sitemaps': SITEMAPS}, name='sitemap'),
    # Documentation de l'API (OpenAPI), pour le dev mobile et le backoffice
    path('api/schema/', SpectacularAPIView.as_view(), name='api-schema'),
    path('api/docs/', api_docs, name='api-docs'),
    path('', include('apps.accounts.urls')),
    path('', include('apps.core.urls')),
]

if settings.DEBUG:
    # En production, Caddy sert /media/ (voir deploy/Caddyfile).
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
