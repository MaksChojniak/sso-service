"""Business-rule failures raised by services; views map them to HTTP responses."""


class ServiceError(Exception):
    """Base class for every failure a service reports to its caller."""

    @property
    def message(self):
        return str(self)


class NotFound(ServiceError):
    """The requested object does not exist."""


class Conflict(ServiceError):
    """The operation clashes with the current state of other records."""


class OperationNotAllowed(ServiceError):
    """The operation is not permitted for this object or user."""


class InvalidCredentials(ServiceError):
    """The supplied login credentials are wrong or the account cannot sign in."""


class OAuthError(ServiceError):
    """Base class for OAuth 2.0 / OIDC protocol errors; `error` is the code sent to the client."""

    error = 'server_error'

    def __init__(self, description=''):
        super().__init__(description or self.error)
        self.description = description


class InvalidClient(OAuthError):
    """Client authentication failed (RFC 6749 §5.2)."""

    error = 'invalid_client'


class InvalidGrant(OAuthError):
    """The authorization code or refresh token is invalid, expired or revoked (RFC 6749 §5.2)."""

    error = 'invalid_grant'


class InvalidOAuthRequest(OAuthError):
    """A required token request parameter is missing (RFC 6749 §5.2)."""

    error = 'invalid_request'


class UnsupportedGrantType(OAuthError):
    """The grant type is not supported by this server (RFC 6749 §5.2)."""

    error = 'unsupported_grant_type'


class InvalidToken(OAuthError):
    """The access token is missing, invalid, expired or revoked (RFC 6750 §3.1)."""

    error = 'invalid_token'


class InvalidAuthorizationRequest(ServiceError):
    """The authorization request cannot be redirected back to the client (bad client or redirect URI)."""


class AuthorizationRedirectError(ServiceError):
    """An authorization error that must be reported to the client via its redirect URI."""

    def __init__(self, redirect_url):
        super().__init__(redirect_url)
        self.redirect_url = redirect_url
