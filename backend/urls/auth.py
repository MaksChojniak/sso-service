from django.urls import path

from handlers.auth import (
    handle_auth_login,
    handle_auth_logout,
    handle_auth_me,
    handle_auth_register,
)

urlpatterns = [
    path('register', handle_auth_register, name='auth-register'),
    path('login', handle_auth_login, name='auth-login'),
    path('logout', handle_auth_logout, name='auth-logout'),
    path('me', handle_auth_me, name='auth-me'),
]
