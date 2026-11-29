"""
Central request handlers.

Each public function in this module is a single entry‑point for one URL
pattern.  It inspects the HTTP method (and, where needed, path parameters)
and delegates to the concrete view function that lives in its own module
(``auth.py``, ``clients.py``, ``database.py``, ``oidc.py``).

All URL patterns in ``config/urls.py`` point here.
"""

from django.http import HttpResponseNotAllowed

# ── Auth ──────────────────────────────────────────────────────────────────
from .auth import (
    admin_login_view,
    login_view,
    logout_view,
    register_view,
    session_me_view,
)

# ── Clients ───────────────────────────────────────────────────────────────
from .clients import (
    list_clients,
    create_client,
    get_client,
    update_client,
    deactivate_client,
    rotate_client_secret,
    rotate_client_keys,
    overview_stats,
)

# ── Database ──────────────────────────────────────────────────────────────
from .database import (
    list_database_models,
    get_database_model_rows,
    create_model_row,
    update_model_row,
    delete_model_row,
)

# ── OIDC ──────────────────────────────────────────────────────────────────
from .oidc import (
    authorize,
    jwks,
    openid_configuration,
    token,
    userinfo,
)


# =========================================================================
#  Auth handlers
# =========================================================================

def handle_auth_register(request):
    """POST /api/v1/auth/register"""
    if request.method == 'POST':
        return register_view(request)
    return HttpResponseNotAllowed(['POST'])


def handle_auth_login(request):
    """POST /api/v1/auth/login"""
    if request.method == 'POST':
        return login_view(request)
    return HttpResponseNotAllowed(['POST'])


def handle_auth_logout(request):
    """POST /api/v1/auth/logout"""
    if request.method == 'POST':
        return logout_view(request)
    return HttpResponseNotAllowed(['POST'])


def handle_auth_me(request):
    """GET /api/v1/auth/me"""
    if request.method == 'GET':
        return session_me_view(request)
    return HttpResponseNotAllowed(['GET'])


def handle_admin_login(request):
    """POST /api/v1/admin/login"""
    if request.method == 'POST':
        return admin_login_view(request)
    return HttpResponseNotAllowed(['POST'])


# =========================================================================
#  Client handlers
# =========================================================================

def handle_clients(request):
    """GET /api/v1/admin/clients/ → list
    POST /api/v1/admin/clients/ → create
    """
    if request.method == 'GET':
        return list_clients(request)
    if request.method == 'POST':
        return create_client(request)
    return HttpResponseNotAllowed(['GET', 'POST'])


def handle_client_detail(request, client_id):
    """GET    /api/v1/admin/clients/<uuid>/ → detail
    PATCH/PUT /api/v1/admin/clients/<uuid>/ → update
    DELETE    /api/v1/admin/clients/<uuid>/ → deactivate
    """
    if request.method == 'GET':
        return get_client(request, client_id)
    if request.method in ('PATCH', 'PUT'):
        return update_client(request, client_id)
    if request.method == 'DELETE':
        return deactivate_client(request, client_id)
    return HttpResponseNotAllowed(['GET', 'PATCH', 'PUT', 'DELETE'])


def handle_client_rotate_secret(request, client_id):
    """POST /api/v1/admin/clients/<uuid>/rotate-secret"""
    if request.method == 'POST':
        return rotate_client_secret(request, client_id)
    return HttpResponseNotAllowed(['POST'])


def handle_client_rotate_keys(request, client_id):
    """POST /api/v1/admin/clients/<uuid>/rotate-keys"""
    if request.method == 'POST':
        return rotate_client_keys(request, client_id)
    return HttpResponseNotAllowed(['POST'])


def handle_clients_overview(request):
    """GET /api/v1/admin/clients/stats/overview"""
    if request.method == 'GET':
        return overview_stats(request)
    return HttpResponseNotAllowed(['GET'])


# =========================================================================
#  Database handlers
# =========================================================================

def handle_database_models(request):
    """GET /api/v1/admin/database/models → list all models"""
    if request.method == 'GET':
        return list_database_models(request)
    return HttpResponseNotAllowed(['GET'])


def handle_database_model(request, model_key):
    """GET  /api/v1/admin/database/models/<key> → list rows
    POST /api/v1/admin/database/models/<key> → create row
    """
    if request.method == 'GET':
        return get_database_model_rows(request, model_key)
    if request.method == 'POST':
        return create_model_row(request, model_key)
    return HttpResponseNotAllowed(['GET', 'POST'])


def handle_database_model_row(request, model_key, pk):
    """PATCH/PUT /api/v1/admin/database/models/<key>/<pk> → update row
    DELETE     /api/v1/admin/database/models/<key>/<pk> → delete row
    """
    if request.method in ('PATCH', 'PUT'):
        return update_model_row(request, model_key, pk)
    if request.method == 'DELETE':
        return delete_model_row(request, model_key, pk)
    return HttpResponseNotAllowed(['PATCH', 'PUT', 'DELETE'])


# =========================================================================
#  OIDC handlers
# =========================================================================

def handle_oidc_discovery(request):
    """GET /.well-known/openid-configuration"""
    if request.method == 'GET':
        return openid_configuration(request)
    return HttpResponseNotAllowed(['GET'])


def handle_oidc_authorize(request):
    """GET/POST /oidc/authorize"""
    if request.method in ('GET', 'POST'):
        return authorize(request)
    return HttpResponseNotAllowed(['GET', 'POST'])


def handle_oidc_token(request):
    """POST /oidc/token"""
    if request.method == 'POST':
        return token(request)
    return HttpResponseNotAllowed(['POST'])


def handle_oidc_userinfo(request):
    """GET /oidc/userinfo"""
    if request.method == 'GET':
        return userinfo(request)
    return HttpResponseNotAllowed(['GET'])


def handle_oidc_jwks(request):
    """GET /oidc/.well-known/jwks.json"""
    if request.method == 'GET':
        return jwks(request)
    return HttpResponseNotAllowed(['GET'])
