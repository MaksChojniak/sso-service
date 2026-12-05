from django import forms
from django.forms import modelform_factory

from services.database import get_editable_fields
from .common import reject_unsupported_fields, validate

DEFAULT_LIMIT = 100
MAX_LIMIT = 250


class RowsQueryForm(forms.Form):
    limit = forms.IntegerField(required=False)
    offset = forms.IntegerField(required=False)

    def clean_limit(self):
        limit = self.cleaned_data['limit']
        if limit is None:
            return DEFAULT_LIMIT
        return min(max(limit, 1), MAX_LIMIT)

    def clean_offset(self):
        return max(self.cleaned_data['offset'] or 0, 0)


def row_form_class(model):
    return modelform_factory(model, fields=[field.name for field in get_editable_fields(model)])


def validate_model_row(model, payload, instance=None):
    """Validate *payload* for a new row, or as a partial update of *instance*; return the bound form."""
    form_class = row_form_class(model)
    reject_unsupported_fields(payload, form_class.base_fields)
    if instance is None:
        return validate(form_class, payload)

    merged_payload = {
        field.name: field.value_from_object(instance)
        for field in get_editable_fields(model)
    }
    merged_payload.update(payload)
    return validate(form_class, merged_payload, instance=instance)
