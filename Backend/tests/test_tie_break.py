"""
test_tie_break.py  -  Engine 4 (Testing and Validation)  -  tie-breaking tests.

WHAT THIS FILE CHECKS
    When two dealers have exactly the same total score, the order is decided by:
        1. higher reliability first
        2. then shorter distance first
        3. then lower dealer id (only to keep the order repeatable)
    Scenarios from docs/ranking-test-list.md:
        T-01  equal score, different reliability   -> more reliable dealer first
        T-02  equal score and reliability, different distance -> nearer dealer first

HOW A TIE IS MADE ON PURPOSE
    The ranking accepts custom weights. By giving 100 points to one factor and 0 to
    the others, we control exactly which factor decides the score:
        weights "distance 100"      -> score depends only on distance
        weights "availability 100"  -> score depends only on availability
    The dealer who SHOULD win is given the HIGHER dealer id, so that the last rule
    (lower id first) would pick the wrong dealer. This proves the first rules work.

WHERE THE EXPECTED RESULTS COME FROM
    From the project rules (tie-break order), not from the program output.

HOW TO RUN
    From the Backend folder:   python -m pytest tests/test_tie_break.py -q
"""

# Import pytest for approximate number checks.
import pytest

# Import the ranking function under test.
from app.services.ranking_service import rank_dealers
# Import the helpers that build test dealers and listings.
from tests.qa_helpers import make_dealer, make_listing

# Weights where only distance counts.
ONLY_DISTANCE = {"price": 0, "availability": 0, "reliability": 0, "distance": 100}
# Weights where only availability counts.
ONLY_AVAILABILITY = {"price": 0, "availability": 100, "reliability": 0, "distance": 0}


def _ids(result):
    """The dealer ids of a result, in ranked order."""
    # Return just the ids so the tests are easy to read.
    return [r.dealer_id for r in result.results]


def test_t01_equal_score_more_reliable_dealer_is_first():
    """T-01: same distance, so same score. Reliability 90 beats reliability 50."""
    # Dealer 1: new dealer, reliability 50, 5 km away.
    low = make_dealer(1, km=5, finished_pickups=2)
    # Dealer 2: reliability 90 (completion 90, rating 4.5), also 5 km away, HIGHER id.
    high = make_dealer(2, km=5, finished_pickups=10, completion_pct=90, avg_rating=4.5)
    # Run the search using only distance for the score.
    result = rank_dealers([low, high], make_listing(), weights=ONLY_DISTANCE)
    # Both scores are 50.0 (distance score 50 at 5 km of 10 km).
    assert [r.score for r in result.results] == pytest.approx([50.0, 50.0], abs=0.01)
    # The more reliable dealer (id 2) is first, although its id is higher.
    assert _ids(result) == [2, 1]


def test_t02_equal_score_and_reliability_nearer_dealer_is_first():
    """T-02: both open on Monday and both new dealers; the nearer dealer wins."""
    # Dealer 1: 7 km away, new dealer (reliability 50).
    far = make_dealer(1, km=7, finished_pickups=2)
    # Dealer 2: 3 km away, new dealer (reliability 50), HIGHER id.
    near = make_dealer(2, km=3, finished_pickups=2)
    # Run the search using only availability for the score.
    result = rank_dealers([far, near], make_listing(), weights=ONLY_AVAILABILITY)
    # Both scores are 100.0 (both work on Monday).
    assert [r.score for r in result.results] == pytest.approx([100.0, 100.0], abs=0.01)
    # The nearer dealer (id 2) is first.
    assert _ids(result) == [2, 1]


def test_reliability_is_checked_before_distance():
    """Reliability is the FIRST tie-break, so it beats a shorter distance."""
    # Dealer 1: very near (2 km) but only reliability 50.
    near_but_new = make_dealer(1, km=2, finished_pickups=2)
    # Dealer 2: farther (8 km) but reliability 90.
    far_but_reliable = make_dealer(2, km=8, finished_pickups=10, completion_pct=90,
                                   avg_rating=4.5)
    # Run the search using only availability, so both score 100.
    result = rank_dealers([near_but_new, far_but_reliable], make_listing(),
                          weights=ONLY_AVAILABILITY)
    # The more reliable dealer is first, even though it is farther away.
    assert _ids(result) == [2, 1]


def test_everything_equal_lower_dealer_id_comes_first():
    """Last rule: if score, reliability and distance are all equal, lower id first."""
    # Three identical dealers, given to the search in a mixed-up order.
    dealers = [make_dealer(3, km=4), make_dealer(1, km=4), make_dealer(2, km=4)]
    # Run the search with the default profile.
    result = rank_dealers(dealers, make_listing())
    # The order is 1, 2, 3.
    assert _ids(result) == [1, 2, 3]


def test_order_does_not_depend_on_the_order_of_the_input_list():
    """The same dealers in a different input order give the same ranking."""
    # Build the two tie dealers from T-01.
    low = make_dealer(1, km=5, finished_pickups=2)
    # The reliable one.
    high = make_dealer(2, km=5, finished_pickups=10, completion_pct=90, avg_rating=4.5)
    # Search with one input order.
    first = rank_dealers([low, high], make_listing(), weights=ONLY_DISTANCE)
    # Search with the reverse input order.
    second = rank_dealers([high, low], make_listing(), weights=ONLY_DISTANCE)
    # The ranking is identical.
    assert _ids(first) == _ids(second) == [2, 1]