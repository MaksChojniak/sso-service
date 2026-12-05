def user_json(user):
    return {
        'id': user.id,
        'email': user.email,
        'username': user.username,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'phone_number': getattr(user, 'phone_number', ''),
        'country': getattr(user, 'country', ''),
        'email_verified': getattr(user, 'email_verified', False),
        'is_staff': user.is_staff,
        'is_admin_user': getattr(user, 'is_admin_user', False),
    }
