from django.urls import path

from handlers.clients import (
    handle_client_detail,
    handle_client_rotate_keys,
    handle_client_rotate_secret,
    handle_clients,
    handle_clients_overview,
)

urlpatterns = [
    path('', handle_clients, name='manage-clients'),
    path('stats/overview', handle_clients_overview, name='admin-overview-stats'),
    path('<uuid:client_id>/', handle_client_detail, name='manage-client'),
    path('<uuid:client_id>/rotate-secret', handle_client_rotate_secret, name='client-rotate-secret'),
    path('<uuid:client_id>/rotate-keys', handle_client_rotate_keys, name='client-rotate-keys'),
]
