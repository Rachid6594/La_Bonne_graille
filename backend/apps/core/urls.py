from django.urls import path

from apps.core import admin_api, api, views

app_name = 'core'

urlpatterns = [
    # Site public
    path('', views.home, name='home'),
    path('lieux/<slug:slug>/', views.place_page, name='place-page'),
    path('robots.txt', views.robots_txt, name='robots'),
    # API publique (appli mobile)
    path('api/categories/', api.CategoryListAPIView.as_view(), name='category-list'),
    path('api/places/', api.PlaceListCreateAPIView.as_view(), name='place-list'),
    path('api/places/geojson/', api.PlaceGeoJSONAPIView.as_view(), name='place-geojson'),
    path('api/places/<uuid:pk>/', api.PlaceDetailAPIView.as_view(), name='place-detail'),
    path('api/places/<uuid:pk>/photos/', api.PlacePhotoListAPIView.as_view(), name='place-photo-list'),
    path(
        'api/places/<uuid:pk>/photos/<uuid:photo_id>/',
        api.PlacePhotoDetailAPIView.as_view(),
        name='place-photo-detail',
    ),
    path('api/places/<uuid:pk>/favorite/', api.FavoriteAPIView.as_view(), name='place-favorite'),
    path('api/places/<uuid:pk>/reviews/', api.PlaceReviewListCreateAPIView.as_view(), name='place-review-list'),
    path('api/reviews/<uuid:pk>/', api.ReviewDetailAPIView.as_view(), name='review-detail'),
    path('api/reviews/<uuid:pk>/photos/', api.ReviewPhotoListAPIView.as_view(), name='review-photo-list'),
    path(
        'api/reviews/<uuid:pk>/photos/<uuid:photo_id>/',
        api.ReviewPhotoDetailAPIView.as_view(),
        name='review-photo-detail',
    ),
    path('api/reports/', api.ReportCreateAPIView.as_view(), name='report-create'),
    path('api/me/places/', api.MyPlacesAPIView.as_view(), name='my-places'),
    path('api/me/reviews/', api.MyReviewsAPIView.as_view(), name='my-reviews'),
    path('api/me/favorites/', api.MyFavoritesAPIView.as_view(), name='my-favorites'),
    # API d'administration (backoffice)
    path('api/admin/dashboard/', admin_api.AdminDashboardAPIView.as_view(), name='admin-dashboard'),
    path('api/admin/places/', admin_api.AdminPlaceListAPIView.as_view(), name='admin-place-list'),
    path('api/admin/places/status/', admin_api.AdminPlaceStatusAPIView.as_view(), name='admin-place-status'),
    path('api/admin/places/<uuid:pk>/', admin_api.AdminPlaceDetailAPIView.as_view(), name='admin-place-detail'),
    path('api/admin/reviews/', admin_api.AdminReviewListAPIView.as_view(), name='admin-review-list'),
    path('api/admin/reviews/hide/', admin_api.AdminReviewHideAPIView.as_view(), name='admin-review-hide'),
    path('api/admin/reviews/publish/', admin_api.AdminReviewPublishAPIView.as_view(), name='admin-review-publish'),
    path('api/admin/reports/', admin_api.AdminReportListAPIView.as_view(), name='admin-report-list'),
    path(
        'api/admin/reports/<uuid:pk>/resolve/',
        admin_api.AdminReportResolveAPIView.as_view(),
        name='admin-report-resolve',
    ),
    path(
        'api/admin/reports/<uuid:pk>/reject/',
        admin_api.AdminReportRejectAPIView.as_view(),
        name='admin-report-reject',
    ),
    path('api/admin/categories/', admin_api.AdminCategoryListAPIView.as_view(), name='admin-category-list'),
    path(
        'api/admin/categories/<uuid:pk>/',
        admin_api.AdminCategoryDetailAPIView.as_view(),
        name='admin-category-detail',
    ),
    path(
        'api/admin/categories/<uuid:pk>/image/',
        admin_api.AdminCategoryImageAPIView.as_view(),
        name='admin-category-image',
    ),
    path(
        'api/admin/categories/<uuid:pk>/icon/',
        admin_api.AdminCategoryIconAPIView.as_view(),
        name='admin-category-icon',
    ),
    path(
        'api/admin/category-icons/',
        admin_api.AdminCategoryIconLibraryAPIView.as_view(),
        name='admin-category-icons',
    ),
]
