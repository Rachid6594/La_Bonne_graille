from django.urls import path

from apps.core import api, views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('api/places/', api.PlaceListCreateAPIView.as_view(), name='place-list'),
    path('api/places/<uuid:pk>/', api.PlaceDetailAPIView.as_view(), name='place-detail'),
]
