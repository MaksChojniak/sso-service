"""Generic admin access to the rows of every model in the `core` app."""
from django.apps import apps
from django.db import IntegrityError, models, transaction

from .exceptions import Conflict, NotFound, OperationNotAllowed

# Never shown in the admin database browser.
EXCLUDED_FIELDS = frozenset({
    'password',
    'client_secret_hash',
    'signing_key_pem',
    'signing_cert_pem',
})

# Shown only in shortened form.
MASKED_FIELDS = frozenset({
    'token',
    'code',
})

# Shown but never editable here.
READ_ONLY_FIELDS = frozenset({
    'is_staff',
    'is_superuser',
    'is_admin_user',
})

# Models holding these fields have a dedicated creation workflow (credentials, hashing).
BLOCKED_CREATION_FIELDS = frozenset({
    'password',
    'client_secret_hash',
    'signing_key_pem',
    'signing_cert_pem',
    'token',
    'code',
})

# Issued credentials (authorization codes, access and refresh tokens) are bound to their user,
# client and request when issued. Re-pointing one at another user would let an admin sign in
# as that user at a relying party, so here they can only be revoked or have their expiry changed.
CREDENTIAL_FIELDS = frozenset({
    'token',
    'code',
})
CREDENTIAL_EDITABLE_FIELDS = frozenset({
    'is_used',
    'revoked',
    'expires_at',
})


def get_core_models():
    return {
        model._meta.model_name: model
        for model in apps.get_app_config('core').get_models()
    }


def get_model(model_key):
    model = get_core_models().get(model_key)
    if model is None:
        raise NotFound('Model not found.')
    return model


def get_visible_fields(model):
    return [
        field for field in model._meta.fields
        if field.name not in EXCLUDED_FIELDS
    ]


def is_credential_model(model):
    return any(field.name in CREDENTIAL_FIELDS for field in model._meta.fields)


def get_editable_fields(model):
    protected_fields = EXCLUDED_FIELDS | MASKED_FIELDS | READ_ONLY_FIELDS
    credential_model = is_credential_model(model)
    return [
        field for field in model._meta.fields
        if field.name not in protected_fields
        and (not credential_model or field.name in CREDENTIAL_EDITABLE_FIELDS)
        and field.editable
        and not field.primary_key
        and not field.auto_created
    ]


def can_create_rows(model):
    model_field_names = {field.name for field in model._meta.fields}
    return not model_field_names.intersection(BLOCKED_CREATION_FIELDS)


def list_models():
    """Return [(key, model, row_count)] for every core model."""
    return [
        (key, model, model.objects.count())
        for key, model in get_core_models().items()
    ]


def get_rows(model, *, limit, offset):
    """Return (rows, total_count) for one page of *model*."""
    queryset = model.objects.all()
    fk_fields = [field.name for field in get_visible_fields(model) if field.is_relation]
    if fk_fields:
        queryset = queryset.select_related(*fk_fields)
    return list(queryset[offset:offset + limit]), queryset.count()


def get_row(model, pk):
    try:
        return model.objects.get(pk=pk)
    except model.DoesNotExist as exc:
        raise NotFound('Object not found.') from exc


def ensure_can_create(model):
    if not can_create_rows(model):
        raise OperationNotAllowed('Use the dedicated admin workflow to create this record.')


def save_row(form):
    """Save a validated row ModelForm (new or existing instance)."""
    try:
        with transaction.atomic():
            return form.save()
    except IntegrityError as exc:
        raise Conflict('Record conflicts with an existing record.') from exc


def delete_row(model, pk):
    instance = get_row(model, pk)
    try:
        instance.delete()
    except models.ProtectedError as exc:
        raise Conflict('This record cannot be deleted while it is referenced by other records.') from exc
