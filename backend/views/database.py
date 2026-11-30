import datetime
import json
import uuid

from django.apps import apps
from django.http import JsonResponse
from django.utils.text import capfirst

from .common import error, staff_access_error

EXCLUDED_FIELDS = frozenset({
    'password',
    'client_secret_hash',
    'signing_key_pem',
    'signing_cert_pem',
})

MASKED_FIELDS = frozenset({
    'token',
    'code',
})


def _mask_value(value):
    text = str(value)
    if not text:
        return ''
    if len(text) <= 12:
        return '••••'
    return f'{text[:8]}…{text[-4:]}'


def _get_core_models():
    return {
        model._meta.model_name: model
        for model in apps.get_app_config('core').get_models()
    }


def _get_visible_fields(model):
    return [
        field for field in model._meta.fields
        if field.name not in EXCLUDED_FIELDS
    ]


def _serialize_field_value(obj, field):
    if field.is_relation:
        related = getattr(obj, field.name, None)
        return str(related) if related is not None else None

    value = getattr(obj, field.name, None)
    if value is None:
        return None
    if field.name in MASKED_FIELDS:
        return _mask_value(value)
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (list, dict)):
        return json.dumps(value)
    return value


def _serialize_instance(obj, fields):
    return {
        field.name: _serialize_field_value(obj, field)
        for field in fields
    }


def _populate_instance_from_data(instance, data):
    """Populate *instance* fields from *data* dict, respecting visible fields.
    Handles foreign keys by assigning related objects via primary key.
    """
    model = type(instance)
    for field in _get_visible_fields(model):
        if field.name in EXCLUDED_FIELDS:
            continue
        if field.name not in data:
            continue
        raw = data[field.name]
        if field.is_relation:
            related_model = field.remote_field.model
            try:
                related_obj = related_model.objects.get(pk=raw)
            except Exception:
                continue
            setattr(instance, field.name, related_obj)
        else:
            setattr(instance, field.name, raw)
    return instance


# ---------------------------------------------------------------------------
# Concrete view functions (called from handlers/database.py)
# ---------------------------------------------------------------------------

def list_database_models(request):
    """GET /api/v1/admin/database/models"""
    err = staff_access_error(request)
    if err:
        return err

    models_data = [
        {
            'key': key,
            'label': model.__name__,
            'count': model.objects.count(),
        }
        for key, model in _get_core_models().items()
    ]
    return JsonResponse({'models': models_data})


def get_database_model_rows(request, model_key):
    """GET /api/v1/admin/database/models/<model_key>"""
    err = staff_access_error(request)
    if err:
        return err

    model = _get_core_models().get(model_key)
    if not model:
        return error('Model not found.', 404)

    try:
        limit = min(max(int(request.GET.get('limit', 100)), 1), 250)
    except ValueError:
        limit = 100
    try:
        offset = max(int(request.GET.get('offset', 0)), 0)
    except ValueError:
        offset = 0

    fields = _get_visible_fields(model)
    columns = [
        {'key': field.name, 'label': capfirst(str(field.verbose_name))}
        for field in fields
    ]

    queryset = model.objects.all()
    fk_fields = [field.name for field in fields if field.is_relation]
    if fk_fields:
        queryset = queryset.select_related(*fk_fields)

    total_count = queryset.count()
    rows = [_serialize_instance(obj, fields) for obj in queryset[offset : offset + limit]]

    return JsonResponse({
        'model': {
            'key': model_key,
            'label': model.__name__,
            'pk_name': model._meta.pk.name,
        },
        'columns': columns,
        'rows': rows,
        'total_count': total_count,
    })


def create_model_row(request, model_key):
    """POST – create a new row for *model_key*."""
    err = staff_access_error(request)
    if err:
        return err
    model = _get_core_models().get(model_key)
    if not model:
        return error('Model not found.', 404)
    try:
        payload = json.loads(request.body)
    except Exception:
        return error('Invalid JSON body.', 400)
    instance = model()
    _populate_instance_from_data(instance, payload)
    try:
        instance.save()
    except Exception as e:
        return error(str(e), 400)
    fields = _get_visible_fields(model)
    return JsonResponse({'created': _serialize_instance(instance, fields)})


def update_model_row(request, model_key, pk):
    """PATCH/PUT – update an existing row identified by *pk*."""
    err = staff_access_error(request)
    if err:
        return err
    model = _get_core_models().get(model_key)
    if not model:
        return error('Model not found.', 404)
    try:
        instance = model.objects.get(pk=pk)
    except model.DoesNotExist:
        return error('Object not found.', 404)
    try:
        payload = json.loads(request.body)
    except Exception:
        return error('Invalid JSON body.', 400)
    _populate_instance_from_data(instance, payload)
    try:
        instance.save()
    except Exception as e:
        return error(str(e), 400)
    fields = _get_visible_fields(model)
    return JsonResponse({'updated': _serialize_instance(instance, fields)})


def delete_model_row(request, model_key, pk):
    """DELETE – delete a row identified by *pk*."""
    err = staff_access_error(request)
    if err:
        return err
    model = _get_core_models().get(model_key)
    if not model:
        return error('Model not found.', 404)
    try:
        instance = model.objects.get(pk=pk)
    except model.DoesNotExist:
        return error('Object not found.', 404)
    instance.delete()
    return JsonResponse({'deleted': True})
