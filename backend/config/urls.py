"""
URL configuration for the SSO service.

Every route points to a service-specific handler in ``handlers``, which dispatches
to the appropriate concrete view function based on the HTTP method.
"""
from django.contrib import admin
from django.urls import path

from handlers.auth import (
    # Auth
    handle_auth_register,
    handle_auth_login,
    handle_auth_logout,
    handle_auth_me,
    handle_admin_login,
)
from handlers.clients import (
    # Clients
    handle_clients,
    handle_client_detail,
    handle_client_rotate_secret,
    handle_client_rotate_keys,
    handle_clients_overview,
)
from handlers.database import (
    # Database
    handle_database_models,
    handle_database_model,
    handle_database_model_row,
)
from handlers.oidc import (
    # OIDC
    handle_oidc_discovery,
    handle_oidc_authorize,
    handle_oidc_token,
    handle_oidc_userinfo,
    handle_oidc_jwks,
)

urlpatterns = [
    # Django admin
    path('admin/', admin.site.urls),

    # ── Auth ──────────────────────────────────────────────────────────────
    path('api/v1/auth/register', handle_auth_register, name='auth-register'),
    path('api/v1/auth/login', handle_auth_login, name='auth-login'),
    path('api/v1/auth/logout', handle_auth_logout, name='auth-logout'),
    path('api/v1/auth/me', handle_auth_me, name='auth-me'),
    path('api/v1/admin/login', handle_admin_login, name='admin-auth-login'),

    # ── Clients ───────────────────────────────────────────────────────────
    path('api/v1/admin/clients/', handle_clients, name='manage-clients'),
    path('api/v1/admin/clients/stats/overview', handle_clients_overview, name='admin-overview-stats'),
    path('api/v1/admin/clients/<uuid:client_id>/', handle_client_detail, name='manage-client'),
    path('api/v1/admin/clients/<uuid:client_id>/rotate-secret', handle_client_rotate_secret, name='client-rotate-secret'),
    path('api/v1/admin/clients/<uuid:client_id>/rotate-keys', handle_client_rotate_keys, name='client-rotate-keys'),

    # ── Database ──────────────────────────────────────────────────────────
    path('api/v1/admin/database/models', handle_database_models, name='admin-database-models'),
    path('api/v1/admin/database/models/<str:model_key>', handle_database_model, name='admin-database-model'),
    path('api/v1/admin/database/models/<str:model_key>/<int:pk>', handle_database_model_row, name='admin-database-model-row'),

    # ── OIDC ──────────────────────────────────────────────────────────────
    path('.well-known/openid-configuration', handle_oidc_discovery, name='oidc-discovery'),
    path('oidc/authorize', handle_oidc_authorize, name='oidc-authorize'),
    path('oidc/token', handle_oidc_token, name='oidc-token'),
    path('oidc/userinfo', handle_oidc_userinfo, name='oidc-userinfo'),
    path('oidc/.well-known/jwks.json', handle_oidc_jwks, name='oidc-jwks'),
]
