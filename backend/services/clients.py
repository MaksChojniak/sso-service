from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.utils import timezone

from models.clients import ClientApplication
from models.tokens import AccessToken
from .crypto import (
    generate_client_secret, generate_rsa_keypair, generate_self_signed_cert,
    hash_client_secret, private_key_to_pem,
)
from .exceptions import NotFound

PAGE_SIZE = 25


def get_client(client_id):
    client = ClientApplication.objects.filter(client_id=client_id).first()
    if client is None:
        raise NotFound('Client application not found.')
    return client


def list_clients(page_number):
    return Paginator(ClientApplication.objects.all(), PAGE_SIZE).get_page(page_number)


def create_client(*, name, service_url, redirect_uris):
    """Create a client with fresh credentials; return (client, plain_secret).

    The plain secret is only available here: the database keeps its hash.
    """
    plain_secret = generate_client_secret()
    private_key = generate_rsa_keypair()
    client = ClientApplication.objects.create(
        name=name,
        service_url=service_url,
        redirect_uris=redirect_uris,
        client_secret_hash=hash_client_secret(plain_secret),
        signing_key_pem=private_key_to_pem(private_key),
        signing_cert_pem=generate_self_signed_cert(private_key, name),
    )
    return client, plain_secret


def update_client(client, changes):
    for field, value in changes.items():
        setattr(client, field, value)
    client.save()
    return client


def deactivate_client(client_id):
    client = get_client(client_id)
    client.is_active = False
    client.save(update_fields=['is_active', 'updated_at'])
    return client


def rotate_client_secret(client_id):
    """Replace the client secret; return (client, new_plain_secret)."""
    client = get_client(client_id)
    new_secret = generate_client_secret()
    client.client_secret_hash = hash_client_secret(new_secret)
    client.save(update_fields=['client_secret_hash', 'updated_at'])
    return client, new_secret


def rotate_client_keys(client_id):
    """Replace the RSA signing keypair and its self-signed certificate."""
    client = get_client(client_id)
    new_key = generate_rsa_keypair()
    client.signing_key_pem = private_key_to_pem(new_key)
    client.signing_cert_pem = generate_self_signed_cert(new_key, client.name)
    client.save(update_fields=['signing_key_pem', 'signing_cert_pem', 'updated_at'])
    return client


def overview_stats():
    """Dashboard metrics for the admin overview panel."""
    return {
        'total_clients': ClientApplication.objects.count(),
        'active_clients': ClientApplication.objects.filter(is_active=True).count(),
        'total_users': get_user_model().objects.count(),
        'active_tokens': AccessToken.objects.filter(revoked=False, expires_at__gt=timezone.now()).count(),
    }


def recent_clients(limit=5):
    return list(ClientApplication.objects.order_by('-created_at')[:limit])
