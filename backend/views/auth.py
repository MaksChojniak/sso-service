from django.contrib.auth import login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie

from serializers.users import user_json
from services import auth as auth_service
from services.exceptions import InvalidCredentials, OperationNotAllowed
from validators.auth import LoginForm, RegisterForm
from validators.common import InvalidRequest, parse_json, validate

from .common import error


def register_view(request):
    """POST /api/v1/auth/register"""
    try:
        form = validate(RegisterForm, parse_json(request))
        user = auth_service.register_user(**form.cleaned_data)
    except InvalidRequest as exc:
        return exc.response()
    login(request, user)
    return JsonResponse({'user': user_json(user)}, status=201)


def login_view(request):
    """POST /api/v1/auth/login"""
    try:
        form = validate(LoginForm, parse_json(request))
        user = auth_service.authenticate_user(**form.cleaned_data)
    except InvalidRequest as exc:
        return exc.response()
    except InvalidCredentials as exc:
        return error(exc.message, 400)
    login(request, user)
    return JsonResponse({'user': user_json(user), 'status': 'authenticated'})


def admin_login_view(request):
    """POST /api/v1/admin/login"""
    try:
        form = validate(LoginForm, parse_json(request))
        user = auth_service.authenticate_admin(**form.cleaned_data)
    except InvalidRequest as exc:
        return exc.response()
    except (InvalidCredentials, OperationNotAllowed) as exc:
        return error(exc.message, 400)
    login(request, user)
    return JsonResponse({'user': user_json(user), 'status': 'authenticated'})


def logout_view(request):
    """POST /api/v1/auth/logout"""
    logout(request)
    return JsonResponse({'status': 'logged_out'})


@ensure_csrf_cookie
def session_me_view(request):
    """GET /api/v1/auth/me"""
    if not request.user.is_authenticated:
        return JsonResponse({'authenticated': False})
    return JsonResponse({'authenticated': True, 'user': user_json(request.user)})
