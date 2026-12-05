import base64
import binascii
from urllib.parse import unquote_plus

from services.exceptions import OAuthError


def client_credentials(request):
    """Return (client_id, client_secret) from HTTP Basic auth or the POST body."""
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Basic '):
        try:
            credentials = base64.b64decode(auth_header[6:], validate=True).decode('utf-8').split(':', 1)
        except (binascii.Error, UnicodeDecodeError) as exc:
            raise OAuthError('invalid_client', 'Malformed authorization header') from exc
        if len(credentials) == 2:
            # RFC 6749 §2.3.1: credentials are form-urlencoded before base64 encoding
            client_id, client_secret = (unquote_plus(value) for value in credentials)
            return client_id, client_secret
    return request.POST.get('client_id'), request.POST.get('client_secret')


def bearer_token(request):
    """Return the access token from the `Authorization: Bearer` header."""
    auth_header = request.headers.get('Authorization', '')
    token = auth_header[7:].strip() if auth_header.startswith('Bearer ') else ''
    if not token:
        raise OAuthError('invalid_token', 'Missing access token')
    return token
