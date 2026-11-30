from django.http import HttpResponseNotAllowed

from views.auth import (
    admin_login_view,
    login_view,
    logout_view,
    register_view,
    session_me_view,
)


def handle_auth_register(request):
    """POST /api/v1/auth/register"""
    if request.method == 'POST':
        return register_view(request)
    return HttpResponseNotAllowed(['POST'])


def handle_auth_login(request):
    """POST /api/v1/auth/login"""
    if request.method == 'POST':
        return login_view(request)
    return HttpResponseNotAllowed(['POST'])


def handle_auth_logout(request):
    """POST /api/v1/auth/logout"""
    if request.method == 'POST':
        return logout_view(request)
    return HttpResponseNotAllowed(['POST'])


def handle_auth_me(request):
    """GET /api/v1/auth/me"""
    if request.method == 'GET':
        return session_me_view(request)
    return HttpResponseNotAllowed(['GET'])


def handle_admin_login(request):
    """POST /api/v1/admin/login"""
    if request.method == 'POST':
        return admin_login_view(request)
    return HttpResponseNotAllowed(['POST'])
