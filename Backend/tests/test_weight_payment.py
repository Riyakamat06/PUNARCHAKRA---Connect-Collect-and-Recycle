"""
test_weight_payment.py  -  Engine 4 (Testing and Validation)  -  weight check and payment tests.

WHAT THIS FILE CHECKS
    At pickup the dealer enters the actual weight and the seller answers Agree or Disagree.
        W-01  difference of 10% or less is NOT flagged; payment = final weight x agreed rate
        W-02  difference ABOVE 10% is flagged and goes to the administrator
        W-03  seller disagrees (even within 10%): administrator approves or cancels
    Money and weights use Decimal (exact numbers), so amounts are exact to 2 decimals.

THE RULES USED (from the project design)
    difference % = |actual - estimated| / estimated x 100
    flagged only when the difference is MORE than 10 (exactly 10.00 is fine)
    payment may be recorded when the seller agreed AND the weight is within the limit,
    or when the administrator approves the dealer's weight
    the administrator may only approve the dealer's weight or cancel the pickup
    amount = final weight x agreed rate per kg, to 2 decimals

WHERE THE EXPECTED RESULTS COME FROM
    From the rules above and docs/ranking-test-list.md (hand calculation), not from
    the program output.

HOW TO RUN
    From the Backend folder:   python -m pytest tests/test_weight_payment.py -q
"""

# Import Decimal so money and weights can be compared exactly.
from decimal import Decimal

# Import pytest for parametrized tests and for checking errors.
import pytest

# Import the error that wrong weights should raise.
from app.errors import InvalidWeight
# Import the functions and choices under test.
from app.services.weight_service import (AdminDecision, PaymentGate, SellerResponse,
                                         check_weight_mismatch, payment_amount,
                                         payment_gate)


# ---------------------------------------------------------------------------
# W-01  within the limit is not flagged, and the payment amount
# ---------------------------------------------------------------------------

def test_w01_ten_percent_more_is_not_flagged():
    """W-01: estimate 100 kg, actual 110 kg is exactly 10.00 percent: fine."""
    # Compare the estimate with the measured weight.
    check = check_weight_mismatch(100, 110)
    # The difference is shown as 10.00 percent.
    assert check.difference_pct == Decimal("10.00")
    # Exactly on the limit is not a mismatch.
    assert check.is_mismatch is False


def test_w01_ten_percent_less_is_not_flagged():
    """W-01: estimate 100 kg, actual 90 kg is exactly 10.00 percent: fine."""
    # Compare the estimate with the measured weight.
    check = check_weight_mismatch(100, 90)
    # The difference is 10.00 percent (the sign does not matter).
    assert check.difference_pct == Decimal("10.00")
    # Exactly on the limit is not a mismatch.
    assert check.is_mismatch is False


def test_w01_just_over_ten_percent_is_flagged():
    """W-01 boundary: 110.01 kg against 100 kg is 10.01 percent: flagged."""
    # Compare the estimate with the measured weight.
    check = check_weight_mismatch(100, 110.01)
    # The difference is 10.01 percent.
    assert check.difference_pct == Decimal("10.01")
    # More than the limit is a mismatch.
    assert check.is_mismatch is True


def test_w01_no_difference_is_zero_percent():
    """W-01: the same weight gives 0.00 percent and no flag."""
    # Compare 100 kg with 100 kg.
    check = check_weight_mismatch(100, 100)
    # Zero difference.
    assert check.difference_pct == Decimal("0.00")
    # Not flagged.
    assert check.is_mismatch is False


def test_flag_uses_the_exact_value_not_the_rounded_one():
    """1000 kg against 1100.01 kg is 10.001 percent: shown as 10.00 but still flagged."""
    # Compare the estimate with the measured weight.
    check = check_weight_mismatch(1000, 1100.01)
    # The shown figure is rounded to 2 decimals.
    assert check.difference_pct == Decimal("10.00")
    # The rule says MORE than 10 percent, so it is flagged.
    assert check.is_mismatch is True


def test_decimal_arithmetic_avoids_float_noise():
    """0.3 kg against 0.33 kg is exactly 10 percent; plain float arithmetic would flag it."""
    # Compare two small weights.
    check = check_weight_mismatch(0.3, 0.33)
    # Exactly 10.00 percent.
    assert check.difference_pct == Decimal("10.00")
    # Not flagged.
    assert check.is_mismatch is False


def test_weights_can_be_given_as_text_or_decimal():
    """The same answer for int, float, text and Decimal inputs."""
    # Text and Decimal inputs.
    check = check_weight_mismatch("100", Decimal("110"))
    # Exactly 10.00 percent.
    assert check.difference_pct == Decimal("10.00")


def test_a_different_limit_can_be_passed():
    """The 10 percent limit is provisional, so it can be changed: 15 percent is fine at limit 15."""
    # 100 kg against 115 kg with a limit of 15 percent.
    check = check_weight_mismatch(100, 115, limit_percent=15)
    # Exactly on the limit is not flagged.
    assert check.is_mismatch is False
    # 100 kg against 116 kg is over the limit of 15 percent.
    assert check_weight_mismatch(100, 116, limit_percent=15).is_mismatch is True


def test_w01_payment_is_final_weight_times_agreed_rate():
    """W-01: 95 kg at Rs 35 per kg is Rs 3325.00; 110 kg at Rs 20.50 is Rs 2255.00."""
    # First example.
    assert payment_amount(95, 35) == Decimal("3325.00")
    # Second example with paise in the rate.
    assert payment_amount(110, "20.50") == Decimal("2255.00")


def test_payment_amount_has_two_decimals():
    """The recorded amount always has exactly two decimals."""
    # A whole-number result still shows .00.
    assert str(payment_amount(10, 5)) == "50.00"


def test_assumption_payment_amount_rounds_half_up():
    """PENDING CONFIRMATION with Riya: 3 kg at Rs 33.335 is Rs 100.005, rounded up to 100.01."""
    # The exact amount is 100.005.
    assert payment_amount(3, "33.335") == Decimal("100.01")


@pytest.mark.parametrize("estimated, actual", [(0, 10), (100, 0), (-5, 10), (100, -1)])
def test_weights_of_zero_or_less_are_refused_in_the_check(estimated, actual):
    """A weight of zero or less makes no sense and must be refused."""
    # The check must refuse.
    with pytest.raises(InvalidWeight):
        # Try the bad weights.
        check_weight_mismatch(estimated, actual)


@pytest.mark.parametrize("weight, rate", [(0, 35), (95, 0), (-1, 35), (95, -5)])
def test_weight_or_rate_of_zero_or_less_is_refused_for_payment(weight, rate):
    """A payment needs a weight and a rate above zero."""
    # The calculation must refuse.
    with pytest.raises(InvalidWeight):
        # Try the bad numbers.
        payment_amount(weight, rate)


# ---------------------------------------------------------------------------
# W-02  more than 10 percent goes to the administrator
# ---------------------------------------------------------------------------

def test_w02_fifteen_percent_difference_goes_to_the_administrator():
    """W-02: estimate 200 kg, actual 230 kg is 15.00 percent; even if the seller agrees."""
    # Compare the estimate with the measured weight.
    check = check_weight_mismatch(200, 230)
    # The difference is 15.00 percent.
    assert check.difference_pct == Decimal("15.00")
    # It is flagged.
    assert check.is_mismatch is True
    # Even with the seller agreeing, the case goes to the administrator.
    assert payment_gate(check.is_mismatch, SellerResponse.AGREE) is PaymentGate.NEEDS_ADMIN_REVIEW


def test_w02_a_weight_far_below_the_estimate_is_flagged_too():
    """W-02: 200 kg estimated and only 170 kg collected is also 15.00 percent."""
    # Compare the estimate with the measured weight.
    check = check_weight_mismatch(200, 170)
    # Flagged.
    assert check.is_mismatch is True


# ---------------------------------------------------------------------------
# W-03  seller disagreement and the administrator's decision
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("is_mismatch, seller, admin, expected", [
    # Seller agrees and the weight is within the limit: payment may be recorded.
    (False, SellerResponse.AGREE, None, PaymentGate.ALLOWED),
    # Seller disagrees even though the weight is within the limit: administrator reviews.
    (False, SellerResponse.DISAGREE, None, PaymentGate.NEEDS_ADMIN_REVIEW),
    # Seller agrees but the weight is over the limit: administrator reviews.
    (True, SellerResponse.AGREE, None, PaymentGate.NEEDS_ADMIN_REVIEW),
    # Seller disagrees and the weight is over the limit: administrator reviews.
    (True, SellerResponse.DISAGREE, None, PaymentGate.NEEDS_ADMIN_REVIEW),
    # The seller has not answered yet and the weight is fine: wait for the seller.
    (False, None, None, PaymentGate.WAITING_FOR_SELLER),
    # The seller has not answered yet and the weight is over the limit: wait for the seller.
    (True, None, None, PaymentGate.WAITING_FOR_SELLER),
    # Administrator approves the dealer's weight after a disagreement: payment allowed.
    (True, SellerResponse.DISAGREE, AdminDecision.APPROVE_DEALER_WEIGHT, PaymentGate.ALLOWED),
    # Administrator cancels the pickup: payment is never recorded.
    (True, SellerResponse.DISAGREE, AdminDecision.CANCEL_PICKUP, PaymentGate.PICKUP_CANCELLED),
    # Administrator cancels even when the seller had agreed.
    (False, SellerResponse.AGREE, AdminDecision.CANCEL_PICKUP, PaymentGate.PICKUP_CANCELLED),
])
def test_w03_payment_gate_decisions(is_mismatch, seller, admin, expected):
    """W-03: every combination of mismatch, seller answer and administrator decision."""
    # Ask the gate and compare with the rule.
    assert payment_gate(is_mismatch, seller, admin) is expected


def test_w03_full_happy_path_within_the_limit():
    """A normal pickup: 105 kg against 100 kg, seller agrees, payment 105 x 32 = 3360.00."""
    # Weight check.
    check = check_weight_mismatch(100, 105)
    # Within the limit.
    assert check.is_mismatch is False
    # The seller agrees, so payment may be recorded.
    assert payment_gate(check.is_mismatch, SellerResponse.AGREE) is PaymentGate.ALLOWED
    # The amount to record.
    assert payment_amount(105, 32) == Decimal("3360.00")


def test_w03_full_path_with_administrator_approval():
    """A big difference: 130 kg against 100 kg, administrator approves, payment 130 x 30 = 3900.00."""
    # Weight check.
    check = check_weight_mismatch(100, 130)
    # Over the limit.
    assert check.is_mismatch is True
    # The seller answered Agree but the case still goes to the administrator.
    assert payment_gate(check.is_mismatch, SellerResponse.AGREE) is PaymentGate.NEEDS_ADMIN_REVIEW
    # The administrator approves the dealer's weight.
    decision = AdminDecision.APPROVE_DEALER_WEIGHT
    # Now payment is allowed.
    assert payment_gate(check.is_mismatch, SellerResponse.AGREE, decision) is PaymentGate.ALLOWED
    # The amount to record uses the approved weight.
    assert payment_amount(130, 30) == Decimal("3900.00")