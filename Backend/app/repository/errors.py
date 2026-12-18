"""Errors raised by the repository layer (Engine 1).

The API layer (FastAPI) can catch these and turn them into HTTP answers:
    NotFoundError      -> 404
    NotAllowedError    -> 403  (right request, wrong person)
    DatabaseRuleError  -> 409 or 422 (the database refused the change; .message says why)
"""


class RepositoryError(Exception):
    """Base class for all repository errors."""


class DatabaseRuleError(RepositoryError):
    """The database refused the change (a CHECK, trigger, UNIQUE index or the
    sp_accept_request procedure). .message is the readable reason, .errno the MySQL code."""

    def __init__(self, message, errno=None):
        super().__init__(message)
        self.message = message
        self.errno = errno


class NotFoundError(RepositoryError):
    """The request / listing / dealer does not exist."""


class NotAllowedError(RepositoryError):
    """The acting user is not the right person for this step."""