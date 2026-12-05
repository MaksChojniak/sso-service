from django.http import HttpResponseNotAllowed
from django.views.decorators.csrf import csrf_exempt

from views.oidc import (
    authorize,
    jwks,
    openid_configuration,
    token,
    userinfo,
)


def handle_oidc_discovery(request):
    """GET /.well-known/openid-configuration"""
    if request.method == 'GET':
        return openid_configuration(request)
    return HttpResponseNotAllowed(['GET'])


@csrf_exempt
def handle_oidc_authorize(request):
    """GET/POST /oidc/authorize"""
    if request.method in ('GET', 'POST'):
        return authorize(request)
    return HttpResponseNotAllowed(['GET', 'POST'])


@csrf_exempt
def handle_oidc_token(request):
    """POST /oidc/token"""
    if request.method == 'POST':
        return token(request)
    return HttpResponseNotAllowed(['POST'])


@csrf_exempt
def handle_oidc_userinfo(request):
    """GET/POST /oidc/userinfo"""
    if request.method in ('GET', 'POST'):
        return userinfo(request)
    return HttpResponseNotAllowed(['GET', 'POST'])


def handle_oidc_jwks(request):
    """GET /oidc/.well-known/jwks.json"""
    if request.method == 'GET':
        return jwks(request)
    return HttpResponseNotAllowed(['GET'])
