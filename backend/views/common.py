from functools import wraps

from django.http import JsonResponse


def error(message, status):
    return JsonResponse({'error': message}, status=status)


def staff_authenticated(view):
    """Allow only authenticated admin-panel users; respond with JSON 401/403 otherwise."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error('Authentication is required.', 401)
        if not request.user.has_admin_access:
            return error('Admin access is required.', 403)
        return view(request, *args, **kwargs)
    return wrapper
