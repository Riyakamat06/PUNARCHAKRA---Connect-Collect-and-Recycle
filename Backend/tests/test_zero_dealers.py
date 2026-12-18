"""
test_zero_dealers.py  -  Engine 4 (Testing and Validation)  -  the "zero dealers" case.

WHAT THIS FILE CHECKS
    Rule BR-22 (FEW_DEALERS warning) applies only when 1 or 2 dealers are eligible.
    When ZERO dealers are eligible, the result has:
        1. the "no dealer found" flag ON, and
        2. NO FEW_DEALERS warning,
    because the "no dealer found" screen already covers that case.

THE FOUR CASES
    Z-01  The dealer list is empty (nobody exists).
    Z-02  Dealers exist, but every one is removed by a hard filter.
          The removed counts must be correct (material 1, distance 1, capacity 1).
    Z-03  One eligible dealer: warning ON, "no dealer found" OFF.
    Z-04  Two eligible dealers: warning ON, "no dealer found" OFF.

WHERE THE EXPECTED RESULTS COME FROM
    From Riya's (Engine 2) written answer of 18 Dec 2026, NOT from running the program.
    Riya's first answer said the opposite, so this rule is PENDING CONFIRMATION
    until she sends the official BR list.

IF A TEST FAILS
    Do not edit Riya's code. Write the problem in docs/defect-log.md and tell Riya.

HOW TO RUN (from inside the Backend folder)
    python -m pytest tests/test_zero_dealers.py -q
"""

# Import the ranking function that we are testing.
from app.services.ranking_service import rank_dealers
# Import the shared helpers that build dealers and listings.
from tests.qa_helpers import make_dealer, make_listing


def _codes(result):
    """Return the list of warning codes found in a search result."""
    # Take the code of every warning and put them in a list.
    return [warning.code for warning in result.warnings]


def test_z01_empty_dealer_list_gives_flag_and_no_warning():
    """Z-01: nobody exists. Flag on, no FEW_DEALERS, nothing removed."""
    # Run the search with an empty list of dealers.
    result = rank_dealers([], make_listing())
    # There are no results to show.
    assert result.results == []
    # No dealer was eligible.
    assert result.eligible_count == 0
    # The "no dealer found" flag must be on.
    assert result.no_dealer_found is True
    # The few-dealers warning must NOT be there (that screen is covered by the flag).
    assert "FEW_DEALERS" not in _codes(result)
    # Nobody existed, so nobody was removed.
    assert result.removed.total == 0


def test_z02_all_dealers_removed_by_filters_gives_flag_and_no_warning():
    """Z-02: three dealers exist, each fails a different filter. All removed."""
    # This dealer has a rate only for wood, but the listing is metal (material filter).
    no_material = make_dealer(1, km=3, rates={"wood": 20.0})
    # This dealer is 12 km away, but the search distance is only 10 km (distance filter).
    too_far = make_dealer(2, km=12)
    # This dealer has capacity 100 kg, but the listing is 200 kg (capacity filter).
    too_small = make_dealer(3, km=3, capacity_kg=100)
    # Run the search with the default listing: 200 kg of metal, 10 km search.
    result = rank_dealers([no_material, too_far, too_small], make_listing())
    # Nobody is left to show.
    assert result.results == []
    # No dealer was eligible.
    assert result.eligible_count == 0
    # The "no dealer found" flag must be on.
    assert result.no_dealer_found is True
    # The few-dealers warning must NOT be there.
    assert "FEW_DEALERS" not in _codes(result)
    # One dealer was removed by the material filter.
    assert result.removed.material == 1
    # One dealer was removed by the distance filter.
    assert result.removed.distance == 1
    # One dealer was removed by the capacity filter.
    assert result.removed.capacity == 1
    # No dealer was removed by the verification filter (the listing is not e-waste).
    assert result.removed.verification == 0
    # The total removed is 3.
    assert result.removed.total == 3


def test_z03_one_eligible_dealer_gives_warning_but_not_the_flag():
    """Z-03: one eligible dealer. Warning on, 'no dealer found' off."""
    # Run the search with one good dealer, 3 km away.
    result = rank_dealers([make_dealer(1, km=3)], make_listing())
    # The few-dealers warning is there (1 is fewer than 3).
    assert "FEW_DEALERS" in _codes(result)
    # But a dealer was found, so the flag must be off.
    assert result.no_dealer_found is False
    # The one dealer is still shown.
    assert len(result.results) == 1


def test_z04_two_eligible_dealers_give_warning_but_not_the_flag():
    """Z-04: two eligible dealers. Warning on, 'no dealer found' off."""
    # Run the search with two good dealers, 3 km and 4 km away.
    result = rank_dealers([make_dealer(1, km=3), make_dealer(2, km=4)], make_listing())
    # The few-dealers warning is there (2 is fewer than 3).
    assert "FEW_DEALERS" in _codes(result)
    # Dealers were found, so the flag must be off.
    assert result.no_dealer_found is False
    # Both dealers are still shown.
    assert len(result.results) == 2