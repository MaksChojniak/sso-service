import base64
import hashlib
import hmac
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import jwt
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction

from models.clients import ClientApplication
from models.tokens import AccessToken, AuthorizationCode, RefreshToken
from .crypto import generate_token, hash_token, public_key_to_jwk, verify_client_secret
from .exceptions import (
    AuthorizationRedirectError, InvalidAuthorizationRequest, InvalidClient, InvalidGrant,
    InvalidOAuthRequest, InvalidToken, UnsupportedGrantType,
)

ACCESS_TOKEN_LIFETIME = 3600


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------

def verify_pkce(code_verifier: str, code_challenge: str, method: str) -> bool:
    """Verify PKCE code_verifier against code_challenge according to RFC 7636."""
    if not code_challenge:
        return True
    if not code_verifier:
        return False

    if method == 'S256':
        digest = hashlib.sha256(code_verifier.encode('ascii')).digest()
        computed = base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')
        return hmac.compare_digest(computed, code_challenge)
    elif method == 'plain' or not method:
        return hmac.compare_digest(code_verifier, code_challenge)
    return False


def create_id_token(client, user, nonce='', scope='openid', issuer=None) -> str:
    """Create a signed OIDC ID Token (JWT) using client's RSA private key (RS256)."""
    now = int(time.time())
    if not issuer:
        issuer = getattr(settings, 'OIDC_ISSUER', 'http://localhost:8000')

    payload = {
        'iss': issuer,
        'sub': str(user.id),
        'aud': str(client.client_id),
        'exp': now + 3600,
        'iat': now,
        'auth_time': now,
    }

    if nonce:
        payload['nonce'] = nonce

    scopes = set(scope.split()) if isinstance(scope, str) else set(scope)

    if 'profile' in scopes:
        payload['name'] = f"{user.first_name} {user.last_name}".strip() or user.username
        payload['preferred_username'] = user.username
    if 'email' in scopes:
        payload['email'] = user.email
        payload['email_verified'] = getattr(user, 'email_verified', False)
    if 'phone' in scopes and getattr(user, 'phone_number', None):
        payload['phone_number'] = user.phone_number

    headers = {
        'kid': str(client.client_id),
        'alg': 'RS256',
    }

    token = jwt.encode(
        payload,
        client.signing_key_pem,
        algorithm='RS256',
        headers=headers,
    )
    return token


def get_user_claims(user, scope='openid') -> dict:
    """Return userinfo claims dict for the provided scopes."""
    scopes = set(scope.split()) if isinstance(scope, str) else set(scope)
    claims = {
        'sub': str(user.id),
    }

    if 'profile' in scopes:
        claims['name'] = f"{user.first_name} {user.last_name}".strip() or user.username
        claims['preferred_username'] = user.username
        if getattr(user, 'country', None):
            claims['country'] = user.country

    if 'email' in scopes:
        claims['email'] = user.email
        claims['email_verified'] = getattr(user, 'email_verified', False)

    if 'phone' in scopes and getattr(user, 'phone_number', None):
        claims['phone_number'] = user.phone_number

    return claims


def get_active_client(client_id):
    """Return the active client for *client_id*, or None when it is unknown or malformed."""
    try:
        return ClientApplication.objects.get(client_id=client_id, is_active=True)
    except (ClientApplication.DoesNotExist, ValidationError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------

def discovery_document(issuer):
    return {
        'issuer': issuer,
        'authorization_endpoint': f"{issuer}/oidc/authorize",
        'token_endpoint': f"{issuer}/oidc/token",
        'userinfo_endpoint': f"{issuer}/oidc/userinfo",
        'jwks_uri': f"{issuer}/oidc/.well-known/jwks.json",
        'response_types_supported': ['code'],
        'subject_types_supported': ['public'],
        'id_token_signing_alg_values_supported': ['RS256'],
        'scopes_supported': ['openid', 'profile', 'email', 'phone'],
        'token_endpoint_auth_methods_supported': ['client_secret_basic', 'client_secret_post'],
        'claims_supported': ['sub', 'iss', 'aud', 'exp', 'iat', 'name', 'preferred_username', 'email', 'email_verified', 'phone_number', 'country'],
        'code_challenge_methods_supported': ['S256', 'plain'],
    }


def signing_keys(client_id=None):
    """Public signing keys (JWK) of every active client, or only of *client_id*."""
    if client_id:
        client = get_active_client(client_id)
        clients = [client] if client else []
    else:
        clients = ClientApplication.objects.filter(is_active=True)
    return [
        public_key_to_jwk(client.signing_key_pem, kid=str(client.client_id))
        for client in clients
        if client.signing_key_pem
    ]


# ---------------------------------------------------------------------------
# Authorization endpoint
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AuthorizationRequest:
    client: ClientApplication
    redirect_uri: str
    scope: str
    state: str
    nonce: str
    code_challenge: str
    code_challenge_method: str


def _redirect_url(redirect_uri, params):
    return f"{redirect_uri}?{urlencode(params)}"


def validate_authorization_request(params):
    """Check an authorization request (RFC 6749 §4.1.1) and return it as an AuthorizationRequest.

    Raises InvalidAuthorizationRequest when the client or redirect URI cannot be trusted,
    and AuthorizationRedirectError for errors that are reported back to the client.
    """
    client_id = params.get('client_id')
    redirect_uri = params.get('redirect_uri')
    state = params.get('state', '')

    if not client_id or not redirect_uri:
        raise InvalidAuthorizationRequest('Missing required parameters: client_id and redirect_uri')

    client = get_active_client(client_id)
    if client is None:
        raise InvalidAuthorizationRequest('Invalid client_id')
    if redirect_uri not in client.redirect_uris:
        raise InvalidAuthorizationRequest('Mismatching redirect_uri')

    if params.get('response_type') != 'code':
        raise AuthorizationRedirectError(
            _redirect_url(redirect_uri, {'error': 'unsupported_response_type', 'state': state}),
        )

    return AuthorizationRequest(
        client=client,
        redirect_uri=redirect_uri,
        scope=params.get('scope') or 'openid',
        state=state,
        nonce=params.get('nonce', ''),
        code_challenge=params.get('code_challenge', ''),
        code_challenge_method=params.get('code_challenge_method', ''),
    )


def issue_authorization_code(auth_request, user):
    """Create an authorization code for *user*; return the client redirect URL carrying it."""
    code = generate_token()
    AuthorizationCode.objects.create(
        code_hash=hash_token(code),
        client=auth_request.client,
        user=user,
        redirect_uri=auth_request.redirect_uri,
        scope=auth_request.scope,
        nonce=auth_request.nonce,
        code_challenge=auth_request.code_challenge,
        code_challenge_method=auth_request.code_challenge_method,
    )
    query_params = {'code': code}
    if auth_request.state:
        query_params['state'] = auth_request.state
    return _redirect_url(auth_request.redirect_uri, query_params)


# ---------------------------------------------------------------------------
# Token endpoint
# ---------------------------------------------------------------------------

def _issue_tokens(client, user, scope, *, with_refresh_token):
    """Create an access token (and optionally a refresh token); return their plain values.

    Only hashes are stored, so this is the only place the plain tokens are available.
    """
    access_token = generate_token()
    access_token_row = AccessToken.objects.create(
        token_hash=hash_token(access_token), client=client, user=user, scope=scope,
    )
    tokens = {'access_token': access_token}
    if with_refresh_token:
        refresh_token = generate_token()
        RefreshToken.objects.create(
            token_hash=hash_token(refresh_token),
            access_token=access_token_row,
            client=client,
            user=user,
            scope=scope,
        )
        tokens['refresh_token'] = refresh_token
    return tokens


def authenticate_client(client_id, client_secret):
    if not client_id:
        raise InvalidClient('Missing client_id')
    client = get_active_client(client_id)
    if client is None:
        raise InvalidClient('Unknown client')
    if not client_secret or not verify_client_secret(client_secret, client.client_secret_hash):
        raise InvalidClient('Invalid client_secret')
    return client


def exchange_token(client, params, issuer):
    """Handle a token request for an authenticated *client*; return the token response dict."""
    grant_type = params.get('grant_type')
    if grant_type == 'authorization_code':
        return _exchange_authorization_code(
            client,
            code=params.get('code'),
            redirect_uri=params.get('redirect_uri'),
            code_verifier=params.get('code_verifier', ''),
            issuer=issuer,
        )
    if grant_type == 'refresh_token':
        return _refresh_access_token(client, params.get('refresh_token'), issuer)
    raise UnsupportedGrantType()


@transaction.atomic
def _exchange_authorization_code(client, *, code, redirect_uri, code_verifier, issuer):
    if not code:
        raise InvalidOAuthRequest('Missing code')

    try:
        auth_code = AuthorizationCode.objects.select_related('user').get(code_hash=hash_token(code), client=client)
    except AuthorizationCode.DoesNotExist as exc:
        raise InvalidGrant('Invalid authorization code') from exc

    if not auth_code.user.is_active:
        raise InvalidGrant('User account is inactive')
    if auth_code.is_used:
        raise InvalidGrant('Authorization code already used')
    if auth_code.is_expired:
        raise InvalidGrant('Authorization code expired')
    if not redirect_uri or auth_code.redirect_uri != redirect_uri:
        raise InvalidGrant('Redirect URI mismatch')
    if not verify_pkce(code_verifier, auth_code.code_challenge, auth_code.code_challenge_method):
        raise InvalidGrant('PKCE verification failed')

    # Atomically mark code as used to prevent concurrent reuse
    updated = AuthorizationCode.objects.filter(pk=auth_code.pk, is_used=False).update(is_used=True)
    if not updated:
        raise InvalidGrant('Authorization code already used')

    tokens = _issue_tokens(client, auth_code.user, auth_code.scope, with_refresh_token=True)
    return {
        'access_token': tokens['access_token'],
        'token_type': 'Bearer',
        'expires_in': ACCESS_TOKEN_LIFETIME,
        'refresh_token': tokens['refresh_token'],
        'id_token': create_id_token(
            client=client,
            user=auth_code.user,
            nonce=auth_code.nonce,
            scope=auth_code.scope,
            issuer=issuer,
        ),
        'scope': auth_code.scope,
    }


def _refresh_access_token(client, refresh_token, issuer):
    if not refresh_token:
        raise InvalidOAuthRequest('Missing refresh_token')

    try:
        rt = RefreshToken.objects.select_related('user').get(token_hash=hash_token(refresh_token), client=client)
    except RefreshToken.DoesNotExist as exc:
        raise InvalidGrant('Invalid refresh token') from exc

    if rt.revoked or rt.is_expired or not rt.user.is_active:
        raise InvalidGrant('Refresh token expired or revoked')

    tokens = _issue_tokens(client, rt.user, rt.scope, with_refresh_token=False)
    return {
        'access_token': tokens['access_token'],
        'token_type': 'Bearer',
        'expires_in': ACCESS_TOKEN_LIFETIME,
        'id_token': create_id_token(client=client, user=rt.user, scope=rt.scope, issuer=issuer),
        'scope': rt.scope,
    }


# ---------------------------------------------------------------------------
# UserInfo endpoint
# ---------------------------------------------------------------------------

def userinfo_claims(token):
    try:
        access_token = AccessToken.objects.select_related('user', 'client').get(token_hash=hash_token(token))
    except AccessToken.DoesNotExist as exc:
        raise InvalidToken('Invalid access token') from exc

    if access_token.revoked or access_token.is_expired or not access_token.user.is_active:
        raise InvalidToken('Access token expired or revoked')
    if not access_token.client.is_active:
        raise InvalidToken('Client application is inactive')

    return get_user_claims(access_token.user, scope=access_token.scope)
