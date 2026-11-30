"""Aggregate URL patterns for the service APIs."""

from django.urls import include, path

urlpatterns = [
    path('api/v1/auth/', include('urls.auth')),
    path('api/v1/admin/', include('urls.admin')),
    path('', include('urls.oidc')),
]
