from django.urls import path

from apps.core import api, views

app_name = 'core'

urlpatterns = [
    # Site public
    path('', views.home, name='home'),
    path('lieux/<slug:slug>/', views.place_page, name='place-page'),
    path('robots.txt', views.robots_txt, name='robots'),
    # API
    path('api/places/', api.PlaceListCreateAPIView.as_view(), name='place-list'),
    path('api/places/geojson/', api.PlaceGeoJSONAPIView.as_view(), name='place-geojson'),
    path('api/places/<uuid:pk>/', api.PlaceDetailAPIView.as_view(), name='place-detail'),
]
