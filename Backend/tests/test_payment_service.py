"""Engine 2: the payment method and chat rules (pure logic, no database)."""
import pytest

from app.errors import InvalidMessage, InvalidPayment
from app.services.payment_service import (check_message, check_message_allowed,
                                          check_payment_method)


def test_cash_needs_no_reference():
    assert check_payment_method("CASH") is None
    assert check_payment_method("CASH", "  ") is None


@pytest.mark.parametrize("method", ["UPI", "BANK_TRANSFER"])
def test_upi_and_bank_transfer_need_a_reference(method):
    with pytest.raises(InvalidPayment):
        check_payment_method(method)
    with pytest.raises(InvalidPayment):
        check_payment_method(method, "   ")
    assert check_payment_method(method, " 4021-XYZ ") == "4021-XYZ"      # trimmed


def test_unknown_method_and_long_reference_are_refused():
    with pytest.raises(InvalidPayment):
        check_payment_method("CHEQUE", "123")
    with pytest.raises(InvalidPayment):
        check_payment_method("UPI", "x" * 61)
    assert check_payment_method("UPI", "x" * 60) == "x" * 60


def test_messages_are_trimmed_and_limited():
    assert check_message("  hello  ") == "hello"
    with pytest.raises(InvalidMessage):
        check_message("   ")
    with pytest.raises(InvalidMessage):
        check_message("x" * 501)
    assert len(check_message("x" * 500)) == 500


@pytest.mark.parametrize("status", ["REQUESTED", "COUNTER_OFFER", "ACCEPTED", "PICKED_UP", "PAID"])
def test_open_requests_take_messages(status):
    check_message_allowed(status)


@pytest.mark.parametrize("status", ["REJECTED", "CANCELLED"])
def test_closed_requests_take_no_messages(status):
    with pytest.raises(InvalidMessage):
        check_message_allowed(status)
