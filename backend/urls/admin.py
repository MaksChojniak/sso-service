from django.urls import include, path

from handlers.auth import handle_admin_login

urlpatterns = [
    path('login', handle_admin_login, name='admin-auth-login'),
    path('clients/', include('urls.clients')),
    path('database/', include('urls.database')),
]
