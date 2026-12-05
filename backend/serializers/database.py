import datetime
import json
import uuid

from django.db import models
from django.utils.text import capfirst

from services.database import MASKED_FIELDS, can_create_rows, get_editable_fields, get_visible_fields


def _mask_value(value):
    text = str(value)
    if not text:
        return ''
    if len(text) <= 12:
        return '••••'
    return f'{text[:8]}…{text[-4:]}'


def _field_value(obj, field):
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


def _form_value(value):
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    return value


def _initial_value(field):
    if not field.has_default():
        return None
    value = field.get_default()
    if callable(value):
        value = value()
    return _form_value(value)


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
    return 'text'


def _form_field_json(field, form_field):
    metadata = {
        'key': field.name,
        'label': capfirst(str(field.verbose_name)),
        'type': _field_type(field),
        'required': form_field.required,
        'max_length': getattr(field, 'max_length', None),
        'initial': _initial_value(field),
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


def row_json(obj):
    return {
        field.name: _field_value(obj, field)
        for field in get_visible_fields(type(obj))
    }


def model_summary_json(key, model, count):
    return {'key': key, 'label': model.__name__, 'count': count}


def model_rows_json(model_key, model, form_class, rows, total_count):
    editable_fields = get_editable_fields(model)
    return {
        'model': {
            'key': model_key,
            'label': model.__name__,
            'pk_name': model._meta.pk.name,
            'create_allowed': can_create_rows(model),
        },
        'columns': [
            {'key': field.name, 'label': capfirst(str(field.verbose_name))}
            for field in get_visible_fields(model)
        ],
        'form_fields': [
            _form_field_json(field, form_class.base_fields[field.name])
            for field in editable_fields
        ],
        'rows': [row_json(obj) for obj in rows],
        'form_values': {
            str(obj.pk): {
                field.name: _form_value(field.value_from_object(obj))
                for field in editable_fields
            }
            for obj in rows
        },
        'total_count': total_count,
    }
