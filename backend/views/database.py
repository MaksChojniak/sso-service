from django.http import JsonResponse

from serializers.database import model_rows_json, model_summary_json, row_json
from services import database as database_service
from services.exceptions import Conflict, NotFound, OperationNotAllowed
from validators.common import InvalidRequest, parse_json, validate
from validators.database import RowsQueryForm, row_form_class, validate_model_row

from .common import error, staff_authenticated


@staff_authenticated
def list_database_models(request):
    """GET /api/v1/admin/database/models"""
    return JsonResponse({
        'models': [
            model_summary_json(key, model, count)
            for key, model, count in database_service.list_models()
        ],
    })


@staff_authenticated
def get_database_model_rows(request, model_key):
    """GET /api/v1/admin/database/models/<model_key>"""
    try:
        model = database_service.get_model(model_key)
        query = validate(RowsQueryForm, request.GET).cleaned_data
        rows, total_count = database_service.get_rows(model, limit=query['limit'], offset=query['offset'])
    except NotFound as exc:
        return error(exc.message, 404)
    except InvalidRequest as exc:
        return exc.response()
    return JsonResponse(model_rows_json(model_key, model, row_form_class(model), rows, total_count))


@staff_authenticated
def create_model_row(request, model_key):
    """POST /api/v1/admin/database/models/<model_key>"""
    try:
        model = database_service.get_model(model_key)
        database_service.ensure_can_create(model)
        form = validate_model_row(model, parse_json(request))
        instance = database_service.save_row(form)
    except NotFound as exc:
        return error(exc.message, 404)
    except OperationNotAllowed as exc:
        return error(exc.message, 400)
    except InvalidRequest as exc:
        return exc.response()
    except Conflict as exc:
        return error(exc.message, 409)
    return JsonResponse({'created': row_json(instance)}, status=201)


@staff_authenticated
def update_model_row(request, model_key, pk):
    """PATCH/PUT /api/v1/admin/database/models/<model_key>/<pk>"""
    try:
        model = database_service.get_model(model_key)
        instance = database_service.get_row(model, pk)
        form = validate_model_row(model, parse_json(request), instance=instance)
        instance = database_service.save_row(form)
    except NotFound as exc:
        return error(exc.message, 404)
    except InvalidRequest as exc:
        return exc.response()
    except Conflict as exc:
        return error(exc.message, 409)
    return JsonResponse({'updated': row_json(instance)})


@staff_authenticated
def delete_model_row(request, model_key, pk):
    """DELETE /api/v1/admin/database/models/<model_key>/<pk>"""
    try:
        model = database_service.get_model(model_key)
        database_service.delete_row(model, pk)
    except NotFound as exc:
        return error(exc.message, 404)
    except Conflict as exc:
        return error(exc.message, 409)
    return JsonResponse({'deleted': True})
