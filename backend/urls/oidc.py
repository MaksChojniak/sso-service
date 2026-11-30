from django.urls import path

from handlers.oidc import (
    handle_oidc_authorize,
    handle_oidc_discovery,
    handle_oidc_jwks,
    handle_oidc_token,
    handle_oidc_userinfo,
)

urlpatterns = [
    path('.well-known/openid-configuration', handle_oidc_discovery, name='oidc-discovery'),
    path('oidc/authorize', handle_oidc_authorize, name='oidc-authorize'),
    path('oidc/token', handle_oidc_token, name='oidc-token'),
    path('oidc/userinfo', handle_oidc_userinfo, name='oidc-userinfo'),
    path('oidc/.well-known/jwks.json', handle_oidc_jwks, name='oidc-jwks'),
]
