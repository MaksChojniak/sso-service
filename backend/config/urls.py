"""
URL configuration for the SSO service.

The service URL patterns are collected in ``urls.urls``.
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    # Django admin
    path('admin/', admin.site.urls),
    path('', include('urls.urls')),
]
