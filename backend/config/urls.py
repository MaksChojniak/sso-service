"""
URL configuration for the SSO service.

API routes are versioned and grouped by service here.
"""
from django.contrib import admin
from django.urls import include, path

from handlers.auth import handle_admin_login

urlpatterns = [
    # Django admin
    path('admin/', admin.site.urls),
    path('api/v1/auth/', include('urls.auth')),
    path('api/v1/admin/login', handle_admin_login, name='admin-auth-login'),
    path('api/v1/admin/clients/', include('urls.clients')),
    path('api/v1/admin/database/', include('urls.database')),
    path('', include('urls.oidc')),
]
