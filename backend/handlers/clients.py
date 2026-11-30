from django.http import HttpResponseNotAllowed

from views.clients import (
    create_client,
    deactivate_client,
    get_client,
    list_clients,
    overview_stats,
    rotate_client_keys,
    rotate_client_secret,
    update_client,
)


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
