from urllib.parse import urlencode

from django.conf import settings
from django.http import HttpResponseRedirect, JsonResponse

from services import oidc as oidc_service
from services.exceptions import (
    AuthorizationRedirectError, InvalidAuthorizationRequest, InvalidClient, InvalidGrant,
    InvalidOAuthRequest, InvalidToken, UnsupportedGrantType,
)
from validators.oidc import bearer_token, client_credentials

from .common import error

def get_issuer(request) -> str:
    default_issuer = getattr(settings, 'OIDC_ISSUER', None)
    if default_issuer:
        return default_issuer
    return request.build_absolute_uri('/')[:-1]


def oauth_error(exc, status):
    """OAuth error response body (RFC 6749 §5.2)."""
    body = {'error': exc.error}
    if exc.description:
        body['error_description'] = exc.description
    return JsonResponse(body, status=status)


def login_redirect(request, params, client):
    """Send the user to the frontend login page, coming back to this authorization request afterwards.

    POST parameters are carried over into a GET URL so they survive the login round-trip.
    """
    login_url = getattr(settings, 'SSO_LOGIN_URL', '/login')
    query = urlencode({
        'next': f"{request.path}?{params.urlencode()}",
        'client_id': str(client.client_id),
        'client_name': client.name,
    })
    return HttpResponseRedirect(f"{login_url}?{query}")


def openid_configuration(request):
    """GET /.well-known/openid-configuration"""
    return JsonResponse(oidc_service.discovery_document(get_issuer(request)))


def jwks(request):
    """GET /oidc/.well-known/jwks.json"""
    return JsonResponse({'keys': oidc_service.signing_keys(request.GET.get('client_id'))})


def authorize(request):
    """GET/POST /oidc/authorize"""
    params = request.POST if request.method == 'POST' else request.GET
    try:
        auth_request = oidc_service.validate_authorization_request(params)
    except InvalidAuthorizationRequest as exc:
        return error(exc.message, 400)
    except AuthorizationRedirectError as exc:
        return HttpResponseRedirect(exc.redirect_url)

    if not request.user.is_authenticated:
        return login_redirect(request, params, auth_request.client)
    return HttpResponseRedirect(oidc_service.issue_authorization_code(auth_request, request.user))


def token(request):
    """POST /oidc/token"""
    try:
        client = oidc_service.authenticate_client(*client_credentials(request))
        tokens = oidc_service.exchange_token(client, request.POST, get_issuer(request))
    except InvalidClient as exc:
        return oauth_error(exc, 401)
    except (InvalidOAuthRequest, InvalidGrant, UnsupportedGrantType) as exc:
        return oauth_error(exc, 400)
    return JsonResponse(tokens)


def userinfo(request):
    """GET/POST /oidc/userinfo"""
    try:
        claims = oidc_service.userinfo_claims(bearer_token(request))
    except InvalidToken as exc:
        return oauth_error(exc, 401)
    return JsonResponse(claims)
