from django.http import HttpResponseNotAllowed

from views.database import (
    create_model_row,
    delete_model_row,
    get_database_model_rows,
    list_database_models,
    update_model_row,
)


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
