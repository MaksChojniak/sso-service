from django.http import JsonResponse

from serializers.clients import client_json, page_json
from services import clients as clients_service
from services.exceptions import NotFound
from validators.clients import ClientApplicationCreateForm, ClientApplicationUpdateForm
from validators.common import InvalidRequest, PageQueryForm, parse_json, validate

from .common import error, staff_authenticated


@staff_authenticated
def list_clients(request):
    """GET /api/v1/admin/clients/"""
    try:
        query = validate(PageQueryForm, request.GET)
        page = clients_service.list_clients(query.cleaned_data['page'])
    except InvalidRequest as exc:
        return exc.response()
    return JsonResponse(page_json(page, client_json))


@staff_authenticated
def create_client(request):
    """POST /api/v1/admin/clients/"""
    try:
        form = validate(ClientApplicationCreateForm, parse_json(request), strict=True)
        client, plain_secret = clients_service.create_client(**form.cleaned_data)
    except InvalidRequest as exc:
        return exc.response()
    return JsonResponse({'client': {**client_json(client), 'client_secret': plain_secret}}, status=201)


@staff_authenticated
def get_client(request, client_id):
    """GET /api/v1/admin/clients/<uuid>/"""
    try:
        client = clients_service.get_client(client_id)
    except NotFound as exc:
        return error(exc.message, 404)
    return JsonResponse({'client': client_json(client)})


@staff_authenticated
def update_client(request, client_id):
    """PATCH/PUT /api/v1/admin/clients/<uuid>/"""
    try:
        client = clients_service.get_client(client_id)
        form = validate(ClientApplicationUpdateForm, parse_json(request), strict=True)
        client = clients_service.update_client(client, form.supplied_data())
    except NotFound as exc:
        return error(exc.message, 404)
    except InvalidRequest as exc:
        return exc.response()
    return JsonResponse({'client': client_json(client)})


@staff_authenticated
def deactivate_client(request, client_id):
    """DELETE /api/v1/admin/clients/<uuid>/"""
    try:
        client = clients_service.deactivate_client(client_id)
    except NotFound as exc:
        return error(exc.message, 404)
    return JsonResponse({'status': 'deactivated', 'client_id': str(client.client_id)})


@staff_authenticated
def rotate_client_secret(request, client_id):
    """POST /api/v1/admin/clients/<uuid>/rotate-secret"""
    try:
        client, new_secret = clients_service.rotate_client_secret(client_id)
    except NotFound as exc:
        return error(exc.message, 404)
    return JsonResponse({
        'status': 'secret_rotated',
        'client_id': str(client.client_id),
        'client_secret': new_secret,
    })


@staff_authenticated
def rotate_client_keys(request, client_id):
    """POST /api/v1/admin/clients/<uuid>/rotate-keys"""
    try:
        client = clients_service.rotate_client_keys(client_id)
    except NotFound as exc:
        return error(exc.message, 404)
    return JsonResponse({
        'status': 'keys_rotated',
        'client_id': str(client.client_id),
        'signing_cert_pem': client.signing_cert_pem,
    })


@staff_authenticated
def overview_stats(request):
    """GET /api/v1/admin/clients/stats/overview"""
    return JsonResponse({
        'stats': clients_service.overview_stats(),
        'recent_clients': [client_json(client) for client in clients_service.recent_clients()],
    })
