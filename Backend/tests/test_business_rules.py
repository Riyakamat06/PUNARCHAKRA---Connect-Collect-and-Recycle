"""
test_business_rules.py  -  Engine 4 (Testing and Validation)  -  other business rule tests.

WHAT THIS FILE CHECKS
    O-01  duplicate listing detection
    O-02  the request status workflow:
          Requested -> Accepted -> Picked Up -> Paid, plus Rejected, Counter-offer, Cancelled.
          Only ONE counter-offer round, wrong jumps are refused, and each move is
          allowed only for the right role (seller, dealer, administrator).

WHERE THE EXPECTED RESULTS COME FROM
    The list of allowed moves below (EXPECTED_MOVES) is written here from the project
    rules (status flow in the project summary and the workflow design notes). It is NOT
    imported from the program, so a wrong entry in the program's own table is caught.

DUPLICATE RULE USED
    Same seller, same category, pins equal to 3 decimals (about 100 m), weight equal when
    rounded to the nearest 5 kg, posted within the last 24 hours.
    A duplicate is a WARNING for the seller, not a block.

HOW TO RUN
    From the Backend folder:   python -m pytest tests/test_business_rules.py -q
"""

# Import datetime tools to build the posting times.
from datetime import datetime, timedelta
# Import product to try every combination of status, status and role.
from itertools import product

# Import pytest for checking that errors are raised.
import pytest

# Import the errors that wrong moves should raise.
from app.errors import InvalidTransition, RoleNotAllowed
# Import the duplicate check functions under test.
from app.services.duplicate_service import ListingRecord, build_index, find_duplicate
# Import the workflow pieces under test.
from app.services.workflow import Role, Status, check_transition, next_statuses

# The moment the new listing is posted (used by all duplicate tests).
NOW = datetime(2026, 12, 14, 12, 0)


# ---------------------------------------------------------------------------
# O-01  duplicate listing
# ---------------------------------------------------------------------------

def _old_listing(posted_at=None, seller_id=7, category="metal", lat=15.3601,
                 lon=75.1203, weight_kg=100, listing_id=1):
    """An earlier listing of seller 7: 100 kg of metal, posted 2 hours before NOW."""
    # If no time is given, use 2 hours before the new listing.
    if posted_at is None:
        # Two hours earlier.
        posted_at = NOW - timedelta(hours=2)
    # Build the record that the duplicate check needs.
    return ListingRecord(listing_id=listing_id, seller_id=seller_id, category=category,
                         lat=lat, lon=lon, weight_kg=weight_kg, posted_at=posted_at)


def _check(old, seller_id=7, category="metal", lat=15.36012, lon=75.12034, weight_kg=98):
    """Look for a duplicate of a new listing (default: same seller, nearly same pin and weight)."""
    # Build the lookup index from the old listing(s).
    index = build_index(old if isinstance(old, list) else [old])
    # Search for a duplicate of the new listing.
    return find_duplicate(index, seller_id, category, lat, lon, weight_kg, NOW)


def test_o01_same_seller_place_and_weight_within_24_hours_is_a_duplicate():
    """O-01: pins 15.36012/75.12034 and 15.3601/75.1203, weights 98 kg and 100 kg, 2 hours apart."""
    # Look for a duplicate.
    found = _check(_old_listing())
    # The earlier listing is found.
    assert found is not None
    # It is listing number 1.
    assert found.listing_id == 1


def test_o01_a_different_seller_is_not_a_duplicate():
    """O-01: seller 8 posting the same load is not a duplicate of seller 7's listing."""
    # Look for a duplicate with a different seller.
    assert _check(_old_listing(), seller_id=8) is None


def test_o01_a_different_category_is_not_a_duplicate():
    """O-01: wood is not a duplicate of metal."""
    # Look for a duplicate with a different category.
    assert _check(_old_listing(), category="wood") is None


def test_o01_posted_25_hours_earlier_is_not_a_duplicate():
    """O-01: outside the 24-hour window."""
    # An old listing from 25 hours ago.
    old = _old_listing(posted_at=NOW - timedelta(hours=25))
    # Not a duplicate.
    assert _check(old) is None


def test_o01_posted_23_hours_earlier_is_still_a_duplicate():
    """O-01: inside the 24-hour window."""
    # An old listing from 23 hours ago.
    old = _old_listing(posted_at=NOW - timedelta(hours=23))
    # A duplicate.
    assert _check(old) is not None


def test_o01_a_clearly_different_weight_is_not_a_duplicate():
    """O-01: 110 kg is not the same load as 100 kg."""
    # Look for a duplicate with weight 110 kg.
    assert _check(_old_listing(), weight_kg=110) is None


def test_o01_a_different_pin_is_not_a_duplicate():
    """O-01: latitude 15.37 is about 1 km away from 15.36."""
    # Look for a duplicate with a different pin.
    assert _check(_old_listing(), lat=15.37) is None


def test_o01_a_listing_from_the_future_is_not_counted():
    """A record dated after 'now' cannot be an earlier listing."""
    # A listing dated one hour after the new one.
    old = _old_listing(posted_at=NOW + timedelta(hours=1))
    # Not a duplicate.
    assert _check(old) is None


def test_o01_the_most_recent_matching_listing_is_returned():
    """When two earlier listings match, the latest one is reported."""
    # An older match and a newer match.
    older = _old_listing(posted_at=NOW - timedelta(hours=10), listing_id=1)
    # The newer one.
    newer = _old_listing(posted_at=NOW - timedelta(hours=1), listing_id=2)
    # Look for a duplicate.
    found = _check([older, newer])
    # The newer listing is reported.
    assert found.listing_id == 2


def test_o01_nothing_posted_before_means_no_duplicate():
    """A seller with no earlier listings has no duplicate."""
    # Look for a duplicate in an empty list.
    assert _check([]) is None


# ---------------------------------------------------------------------------
# O-02  status workflow
# ---------------------------------------------------------------------------

S, R = Status, Role

# The allowed moves, written from the project rules: (from, to) -> roles allowed.
EXPECTED_MOVES = {
    (S.REQUESTED,     S.ACCEPTED):      {R.DEALER},            # dealer accepts
    (S.REQUESTED,     S.REJECTED):      {R.DEALER},            # dealer rejects
    (S.REQUESTED,     S.COUNTER_OFFER): {R.DEALER},            # the one counter-offer
    (S.REQUESTED,     S.CANCELLED):     {R.SELLER},            # seller withdraws
    (S.COUNTER_OFFER, S.ACCEPTED):      {R.SELLER},            # seller accepts the counter
    (S.COUNTER_OFFER, S.REJECTED):      {R.SELLER},            # seller rejects the counter
    (S.COUNTER_OFFER, S.CANCELLED):     {R.SELLER},            # seller withdraws
    (S.ACCEPTED,      S.PICKED_UP):     {R.DEALER},            # dealer collects
    (S.ACCEPTED,      S.CANCELLED):     {R.SELLER, R.DEALER},  # cancel before pickup
    (S.PICKED_UP,     S.PAID):          {R.DEALER},            # payment recorded
    (S.PICKED_UP,     S.CANCELLED):     {R.ADMIN},             # administrator only, after pickup
}


def test_o02_there_are_eleven_moves_and_twelve_move_role_pairs():
    """A sanity check on the list above: 11 moves, 12 (move, role) pairs."""
    # Eleven different moves.
    assert len(EXPECTED_MOVES) == 11
    # Twelve move-and-role pairs (one move has two roles).
    assert sum(len(roles) for roles in EXPECTED_MOVES.values()) == 12


def test_o02_every_allowed_move_is_accepted():
    """All 12 allowed (move, role) pairs pass quietly."""
    # Go through every allowed move.
    for (current, target), roles in EXPECTED_MOVES.items():
        # And every role that may make it.
        for role in roles:
            # The check must not raise anything.
            check_transition(current, target, role)


def test_o02_every_other_combination_is_refused_with_the_right_error():
    """All 147 combinations of status, status and role: the 135 others are refused."""
    # Count how many combinations were refused.
    refused = 0
    # Try every combination of current status, target status and role.
    for current, target, role in product(Status, Status, Role):
        # Work out the roles allowed for this move (none if the move does not exist).
        allowed = EXPECTED_MOVES.get((current, target))
        # Allowed combinations are checked in another test.
        if allowed is not None and role in allowed:
            # Skip.
            continue
        # A move that does not exist must give InvalidTransition; a wrong role gives RoleNotAllowed.
        wanted = InvalidTransition if allowed is None else RoleNotAllowed
        # The check must raise the wanted error.
        with pytest.raises(wanted):
            # Try the move.
            check_transition(current, target, role)
        # Count it.
        refused += 1
    # 7 x 7 x 3 = 147 combinations, 12 allowed, so 135 refused.
    assert refused == 135


def test_o02_only_one_counter_offer_round():
    """O-02: a counter-offer cannot be answered with another counter-offer."""
    # Seller tries to counter the counter.
    with pytest.raises(InvalidTransition):
        # Move Counter-offer to Counter-offer.
        check_transition(Status.COUNTER_OFFER, Status.COUNTER_OFFER, Role.SELLER)
    # Dealer cannot counter twice either.
    with pytest.raises(InvalidTransition):
        # Move Counter-offer to Counter-offer as the dealer.
        check_transition(Status.COUNTER_OFFER, Status.COUNTER_OFFER, Role.DEALER)


def test_o02_a_status_jump_is_refused():
    """O-02: Requested cannot jump to Paid, or to Picked Up."""
    # Requested to Paid.
    with pytest.raises(InvalidTransition):
        # Try the jump.
        check_transition(Status.REQUESTED, Status.PAID, Role.DEALER)
    # Requested to Picked Up.
    with pytest.raises(InvalidTransition):
        # Try the jump.
        check_transition(Status.REQUESTED, Status.PICKED_UP, Role.DEALER)
    # Accepted to Paid (pickup step skipped).
    with pytest.raises(InvalidTransition):
        # Try the jump.
        check_transition(Status.ACCEPTED, Status.PAID, Role.DEALER)


def test_o02_wrong_role_is_refused():
    """O-02: a seller cannot accept at the Requested stage; a dealer cannot withdraw it."""
    # The seller cannot accept a request (only the dealer can).
    with pytest.raises(RoleNotAllowed):
        # Try as seller.
        check_transition(Status.REQUESTED, Status.ACCEPTED, Role.SELLER)
    # The dealer cannot cancel at Requested (the dealer rejects instead).
    with pytest.raises(RoleNotAllowed):
        # Try as dealer.
        check_transition(Status.REQUESTED, Status.CANCELLED, Role.DEALER)
    # The seller cannot mark the pickup as done.
    with pytest.raises(RoleNotAllowed):
        # Try as seller.
        check_transition(Status.ACCEPTED, Status.PICKED_UP, Role.SELLER)


def test_o02_after_pickup_only_the_administrator_can_cancel():
    """O-02: once Picked Up, seller and dealer cannot cancel; the administrator can."""
    # Seller cannot cancel after pickup.
    with pytest.raises(RoleNotAllowed):
        # Try as seller.
        check_transition(Status.PICKED_UP, Status.CANCELLED, Role.SELLER)
    # Dealer cannot cancel after pickup.
    with pytest.raises(RoleNotAllowed):
        # Try as dealer.
        check_transition(Status.PICKED_UP, Status.CANCELLED, Role.DEALER)
    # The administrator can.
    check_transition(Status.PICKED_UP, Status.CANCELLED, Role.ADMIN)


def test_o02_before_pickup_seller_and_dealer_can_cancel_an_accepted_request():
    """O-02: an Accepted request can be cancelled by the seller or the dealer."""
    # Seller cancels.
    check_transition(Status.ACCEPTED, Status.CANCELLED, Role.SELLER)
    # Dealer cancels.
    check_transition(Status.ACCEPTED, Status.CANCELLED, Role.DEALER)


def test_o02_final_statuses_have_no_way_out():
    """O-02: Paid, Rejected and Cancelled are final for every role."""
    # The three final statuses.
    for final in (Status.PAID, Status.REJECTED, Status.CANCELLED):
        # Every possible target.
        for target, role in product(Status, Role):
            # Nothing may leave a final status.
            with pytest.raises(InvalidTransition):
                # Try the move.
                check_transition(final, target, role)


def test_o02_the_normal_path_from_request_to_payment():
    """The happy path: Requested, Accepted, Picked Up, Paid, each by the right role."""
    # Dealer accepts.
    check_transition(Status.REQUESTED, Status.ACCEPTED, Role.DEALER)
    # Dealer collects the scrap.
    check_transition(Status.ACCEPTED, Status.PICKED_UP, Role.DEALER)
    # Dealer records the payment.
    check_transition(Status.PICKED_UP, Status.PAID, Role.DEALER)


def test_o02_the_counter_offer_path():
    """The counter-offer path: Requested, Counter-offer, Accepted by the seller."""
    # Dealer makes one counter-offer.
    check_transition(Status.REQUESTED, Status.COUNTER_OFFER, Role.DEALER)
    # Seller accepts it.
    check_transition(Status.COUNTER_OFFER, Status.ACCEPTED, Role.SELLER)


def test_o02_buttons_offered_to_each_role():
    """next_statuses() tells the screen which buttons to show."""
    # A dealer looking at a new request can accept, counter or reject.
    assert [s.value for s in next_statuses(Status.REQUESTED, Role.DEALER)] == [
        "ACCEPTED", "COUNTER_OFFER", "REJECTED"]
    # The seller can only withdraw a new request.
    assert [s.value for s in next_statuses(Status.REQUESTED, Role.SELLER)] == ["CANCELLED"]
    # After a counter-offer the seller can accept, reject or withdraw.
    assert [s.value for s in next_statuses(Status.COUNTER_OFFER, Role.SELLER)] == [
        "ACCEPTED", "CANCELLED", "REJECTED"]
    # The administrator has no button on an accepted request.
    assert next_statuses(Status.ACCEPTED, Role.ADMIN) == []
    # The administrator can cancel after pickup.
    assert [s.value for s in next_statuses(Status.PICKED_UP, Role.ADMIN)] == ["CANCELLED"]