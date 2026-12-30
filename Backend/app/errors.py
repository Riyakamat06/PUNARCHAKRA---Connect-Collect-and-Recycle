"""
errors.py  -  the error types the Logic engine can raise.

WHY
    The Gate 2 interface contract promises that the Logic engine answers bad
    input with a NAMED error (for example InvalidRadius), never a crash. The
    Interface engine (FastAPI) catches DomainError, reads its code, message and
    http_status, and sends the standard error response of Gate 2 section 3.3:

        {"success": false, "code": "...", "message": "...", "details": {...}}

HTTP meaning used by the project:
    400 invalid input | 403 role not allowed | 409 rule or state conflict
"""


class DomainError(Exception):
    """Base class of every rule/validation error in the Logic engine."""

    code = "DOMAIN_ERROR"
    http_status = 400

    def __init__(self, message, **details):
        super().__init__(message)
        self.message = message
        self.details = details

    def to_dict(self):
        """The standard error body (Gate 2, section 3.3)."""
        return {"success": False, "code": self.code,
                "message": self.message, "details": self.details}


# ---- 400: the input itself is wrong ---------------------------------------

class InvalidRadius(DomainError):
    code = "INVALID_RADIUS"


class InvalidWeight(DomainError):
    code = "INVALID_WEIGHT"


class InvalidCategory(DomainError):
    code = "INVALID_CATEGORY"


class InvalidPayment(DomainError):
    """The payment method is not allowed, or a reference number is missing."""
    code = "INVALID_PAYMENT"


class InvalidMessage(DomainError):
    """A chat message is empty or too long."""
    code = "INVALID_MESSAGE"


class InvalidLocation(DomainError):
    """The map pin is outside the valid latitude/longitude range."""
    code = "INVALID_LOCATION"


class InvalidDealerData(DomainError):
    code = "INVALID_DEALER_DATA"


class InvalidPhotos(DomainError):
    code = "INVALID_PHOTOS"


class InvalidPickupDate(DomainError):
    code = "INVALID_PICKUP_DATE"


class InvalidRequest(DomainError):
    """A parameter such as k (how many results) is not usable."""
    code = "INVALID_REQUEST"


class WeightsInvalid(DomainError):
    """The ranking weights do not add up to 100 (Gate 2 contract: WeightsInvalid)."""
    code = "WEIGHTS_INVALID"


# ---- 403 / 409: the action is not allowed --------------------------------

class RoleNotAllowed(DomainError):
    code = "ROLE_NOT_ALLOWED"
    http_status = 403


class InvalidTransition(DomainError):
    code = "INVALID_TRANSITION"
    http_status = 409


# ---- 401 / 404 / 409: access and state problems found by the API layer ----

class AuthError(DomainError):
    """Missing, wrong or expired login."""
    code = "AUTH_REQUIRED"
    http_status = 401


class NotFound(DomainError):
    code = "NOT_FOUND"
    http_status = 404


class Conflict(DomainError):
    """The action clashes with the current data (duplicate email, already assigned...)."""
    code = "CONFLICT"
    http_status = 409


class DuplicateListing(Conflict):
    """The same seller posted the same listing again within 24 hours (BR duplicate rule)."""
    code = "DUPLICATE_LISTING"


class PaymentNotAllowed(Conflict):
    """Payment cannot be recorded yet (seller has not agreed, or admin review is pending)."""
    code = "PAYMENT_NOT_ALLOWED"
