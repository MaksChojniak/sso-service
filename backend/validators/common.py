import json

from django import forms
from django.http import JsonResponse


class InvalidRequest(Exception):
    """The request is malformed or fails validation; carries the JSON error response to return."""

    def __init__(self, body, status=400):
        super().__init__(body)
        self.body = body
        self.status = status

    def response(self):
        return JsonResponse(self.body, status=self.status)


def parse_json(request):
    """Return the request body as a dict, or raise InvalidRequest."""
    if request.content_type != 'application/json':
        raise InvalidRequest({'error': 'Content-Type must be application/json.'}, status=415)
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InvalidRequest({'error': 'Request body must contain valid JSON.'}) from exc
    if not isinstance(data, dict):
        raise InvalidRequest({'error': 'Request body must be a JSON object.'})
    return data


def validate(form_class, data, *, strict=False, **form_kwargs):
    """Bind *data* to *form_class* and return the valid form, or raise InvalidRequest.

    With strict=True keys the form does not declare are rejected instead of ignored.
    """
    form = form_class(data=data, **form_kwargs)
    if strict:
        reject_unsupported_fields(data, form.fields)
    if not form.is_valid():
        raise InvalidRequest({'errors': form.errors.get_json_data()})
    return form


def reject_unsupported_fields(data, allowed_fields):
    unsupported = set(data) - set(allowed_fields)
    if unsupported:
        raise InvalidRequest({
            'errors': {'fields': [f'Unsupported fields: {", ".join(sorted(unsupported))}.']},
        })


class PageQueryForm(forms.Form):
    page = forms.IntegerField(min_value=1, required=False)

    def clean_page(self):
        return self.cleaned_data['page'] or 1
