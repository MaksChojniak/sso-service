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
    """An OAuth 2.0 / OIDC protocol error (RFC 6749 §5.2, RFC 6750 §3.1)."""

    def __init__(self, error, description=''):
        super().__init__(description or error)
        self.error = error
        self.description = description


class InvalidAuthorizationRequest(ServiceError):
    """The authorization request cannot be redirected back to the client (bad client or redirect URI)."""


class AuthorizationRedirectError(ServiceError):
    """An authorization error that must be reported to the client via its redirect URI."""

    def __init__(self, redirect_url):
        super().__init__(redirect_url)
        self.redirect_url = redirect_url
