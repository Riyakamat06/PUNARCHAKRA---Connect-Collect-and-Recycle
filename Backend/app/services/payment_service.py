"""
payment_service.py  -  the payment and chat rules (Engine 2: Logic and Rule).

Pure functions: no database, no web framework. The same rules are checked again by
the database (CHECK constraints and triggers), so this file gives the user a clear
message early and the database stays the last guard.

PAYMENT RULES
    * the method is Cash, UPI or Bank transfer
    * UPI and Bank transfer need a reference number (transaction id), Cash does not
    * the reference is trimmed and at most 60 characters
    (the AMOUNT rule - actual weight x agreed rate - is in weight_service.payment_amount)

CHAT RULES
    * a message is not empty after trimming and at most 500 characters
    * messages can be written only while the request is open: Requested,
      Counter-offer, Accepted, Picked Up or Paid. A Rejected or Cancelled request
      is closed. (WHO may write - only the seller and the dealer of that request -
      is checked by the route and again by the database.)
"""
from .workflow import Status
from ..errors import InvalidMessage, InvalidPayment

PAYMENT_METHODS = ("CASH", "UPI", "BANK_TRANSFER")
MAX_REFERENCE_LENGTH = 60
MAX_MESSAGE_LENGTH = 500
CLOSED_STATUSES = (Status.REJECTED, Status.CANCELLED)


def check_payment_method(method, reference=None):
    """Return the cleaned reference (or None). Raise InvalidPayment when the rule is broken."""
    if method not in PAYMENT_METHODS:
        raise InvalidPayment("Payment method must be Cash, UPI or Bank transfer.", method=method)
    cleaned = (reference or "").strip()
    if method != "CASH" and not cleaned:
        raise InvalidPayment("A reference number is required for UPI and Bank transfer.", method=method)
    if len(cleaned) > MAX_REFERENCE_LENGTH:
        raise InvalidPayment(f"The reference can have at most {MAX_REFERENCE_LENGTH} characters.")
    return cleaned or None


def check_message(body):
    """Return the trimmed message text. Raise InvalidMessage when empty or too long."""
    text = (body or "").strip()
    if not text:
        raise InvalidMessage("A message cannot be empty.")
    if len(text) > MAX_MESSAGE_LENGTH:
        raise InvalidMessage(f"A message can have at most {MAX_MESSAGE_LENGTH} characters.")
    return text


def check_message_allowed(status):
    """A closed (Rejected or Cancelled) request takes no new messages."""
    if Status(status) in CLOSED_STATUSES:
        raise InvalidMessage("This request is closed, so no more messages can be sent.", status=str(status))
