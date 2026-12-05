from django.contrib.auth import authenticate, get_user_model

from .exceptions import InvalidCredentials, OperationNotAllowed

User = get_user_model()


def register_user(*, email, password, first_name='', last_name='', phone_number='', country=''):
    return User.objects.create_user(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        phone_number=phone_number,
        country=country,
    )


def authenticate_user(email, password):
    """Return the active user for the credentials, or raise InvalidCredentials."""
    user = authenticate(username=email, password=password)
    if user is None:
        raise InvalidCredentials('Invalid email or password.')
    if not user.is_active:
        raise InvalidCredentials('This user account is inactive.')
    return user


def authenticate_admin(email, password):
    """Like authenticate_user, but also require admin-panel access."""
    user = authenticate_user(email, password)
    if not user.has_admin_access:
        raise OperationNotAllowed('Admin privileges required.')
    return user
