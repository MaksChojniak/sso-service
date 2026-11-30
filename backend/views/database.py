import datetime
import json
import uuid

from django.apps import apps
from django.db import IntegrityError, models, transaction
from django.forms import modelform_factory
from django.http import JsonResponse
from django.utils.text import capfirst

from .common import error, form_errors, request_data, staff_access_error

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

READ_ONLY_FIELDS = frozenset({
    'is_staff',
    'is_superuser',
    'is_admin_user',
})

BLOCKED_CREATION_FIELDS = frozenset({
    'password',
    'client_secret_hash',
    'signing_key_pem',
    'signing_cert_pem',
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


def _get_editable_fields(model):
    protected_fields = EXCLUDED_FIELDS | MASKED_FIELDS | READ_ONLY_FIELDS
    return [
        field for field in model._meta.fields
        if field.name not in protected_fields
        and field.editable
        and not field.primary_key
        and not field.auto_created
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


def _serialize_form_value(value):
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    return value


def _serialize_initial_value(field):
    if not field.has_default():
        return None
    value = field.get_default()
    if callable(value):
        value = value()
    return _serialize_form_value(value)


def _serialize_instance(obj, fields):
    return {
        field.name: _serialize_field_value(obj, field)
        for field in fields
    }


def _get_form_class(model):
    return modelform_factory(model, fields=[field.name for field in _get_editable_fields(model)])


def _field_type(field):
    if field.is_relation:
        return 'relation'
    if isinstance(field, models.BooleanField):
        return 'boolean'
    if isinstance(field, models.DateTimeField):
        return 'datetime-local'
    if isinstance(field, models.DateField):
        return 'date'
    if isinstance(field, (models.IntegerField, models.FloatField, models.DecimalField)):
        return 'number'
    if isinstance(field, models.URLField):
        return 'url'
    if isinstance(field, models.EmailField):
        return 'email'
    if isinstance(field, models.JSONField):
        return 'json'
    if isinstance(field, models.TextField):
        return 'text'
    return 'text'


def _form_field_metadata(field, form_field):
    metadata = {
        'key': field.name,
        'label': capfirst(str(field.verbose_name)),
        'type': _field_type(field),
        'required': form_field.required,
        'max_length': getattr(field, 'max_length', None),
        'initial': _serialize_initial_value(field),
    }

    if field.choices:
        metadata['choices'] = [
            {'value': value, 'label': str(label)}
            for value, label in field.choices
            if value != ''
        ]
    elif field.is_relation:
        metadata['options'] = [
            {'value': str(option.pk), 'label': str(option)}
            for option in form_field.queryset
        ]

    return metadata


def _can_create_model_row(model):
    model_field_names = {field.name for field in model._meta.fields}
    return not model_field_names.intersection(BLOCKED_CREATION_FIELDS)


def _unsupported_fields(data, form_class):
    unsupported = set(data) - set(form_class.base_fields)
    if not unsupported:
        return None
    return JsonResponse({
        'errors': {
            'fields': [f'Unsupported fields: {", ".join(sorted(unsupported))}.'],
        },
    }, status=400)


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
    form_class = _get_form_class(model)
    form_fields = [
        _form_field_metadata(field, form_class.base_fields[field.name])
        for field in _get_editable_fields(model)
    ]

    queryset = model.objects.all()
    fk_fields = [field.name for field in fields if field.is_relation]
    if fk_fields:
        queryset = queryset.select_related(*fk_fields)

    total_count = queryset.count()
    page = list(queryset[offset : offset + limit])
    rows = [_serialize_instance(obj, fields) for obj in page]
    form_values = {
        str(obj.pk): {
            field.name: _serialize_form_value(field.value_from_object(obj))
            for field in _get_editable_fields(model)
        }
        for obj in page
    }

    return JsonResponse({
        'model': {
            'key': model_key,
            'label': model.__name__,
            'pk_name': model._meta.pk.name,
            'create_allowed': _can_create_model_row(model),
        },
        'columns': columns,
        'form_fields': form_fields,
        'rows': rows,
        'form_values': form_values,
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
    if not _can_create_model_row(model):
        return error('Use the dedicated admin workflow to create this record.', 400)

    payload, error_response = request_data(request)
    if error_response:
        return error_response
    form_class = _get_form_class(model)
    unsupported_response = _unsupported_fields(payload, form_class)
    if unsupported_response:
        return unsupported_response
    form = form_class(data=payload)
    if not form.is_valid():
        return form_errors(form)

    try:
        with transaction.atomic():
            instance = form.save()
    except IntegrityError:
        return error('Record conflicts with an existing record.', 400)
    fields = _get_visible_fields(model)
    return JsonResponse({'created': _serialize_instance(instance, fields)}, status=201)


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
    payload, error_response = request_data(request)
    if error_response:
        return error_response
    form_class = _get_form_class(model)
    unsupported_response = _unsupported_fields(payload, form_class)
    if unsupported_response:
        return unsupported_response
    merged_payload = {
        field.name: field.value_from_object(instance)
        for field in _get_editable_fields(model)
    }
    merged_payload.update(payload)
    form = form_class(data=merged_payload, instance=instance)
    if not form.is_valid():
        return form_errors(form)

    try:
        with transaction.atomic():
            instance = form.save()
    except IntegrityError:
        return error('Record conflicts with an existing record.', 400)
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
    try:
        instance.delete()
    except models.ProtectedError:
        return error('This record cannot be deleted while it is referenced by other records.', 409)
    return JsonResponse({'deleted': True})
