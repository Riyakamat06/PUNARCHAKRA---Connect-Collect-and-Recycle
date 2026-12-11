"""
test_profiles.py  -  Engine 4 (Testing and Validation)  -  ranking profile tests.

WHAT THIS FILE CHECKS
    The system has two ranking profiles (points out of 100 for each factor):
                          price  availability  reliability  distance
        Best Price (default)  40        25           20          15
        Nearest and Trusted   20        15           30          35
    Scenarios from docs/ranking-test-list.md:
        P-01  Best Price profile on three dealers
        P-02  Nearest and Trusted profile on the SAME dealers; the order must change
    This is also the Theme 2 comparison: the same search under both profiles.

THE THREE DEALERS (all work every day, so availability is 100 for all)
    X: id 1, rate 40, 8 km away, reliability 60  (completion 60, rating 3.0)
    Y: id 2, rate 24, 1 km away, reliability 95  (completion 95, rating 4.75)
    Z: id 3, rate 36, 4 km away, reliability 80  (completion 80, rating 4.0)

EXPECTED TOTALS (calculated by hand, see docs/ranking-test-list.md section 4)
    Best Price          : Z 86.0, Y 81.5, X 80.0
    Nearest and Trusted : Y 87.0, Z 78.0, X 60.0

HOW TO RUN
    From the Backend folder:   python -m pytest tests/test_profiles.py -q
"""

# Import pytest for approximate number checks.
import pytest

# Import the ranking function under test.
from app.services.ranking_service import rank_dealers
# Import the helpers that build test dealers and listings.
from tests.qa_helpers import make_dealer, make_listing

# Allowed difference when comparing decimal numbers.
TOLERANCE = 0.01


def _dealers_x_y_z():
    """The three dealers X, Y and Z described at the top of this file."""
    # X: highest rate (40) but far away (8 km) and not very reliable (60).
    x = make_dealer(1, km=8, rates={"metal": 40.0}, finished_pickups=10,
                    completion_pct=60, avg_rating=3.0)
    # Y: lowest rate (24) but very near (1 km) and very reliable (95).
    y = make_dealer(2, km=1, rates={"metal": 24.0}, finished_pickups=10,
                    completion_pct=95, avg_rating=4.75)
    # Z: middle on everything: rate 36, 4 km, reliability 80.
    z = make_dealer(3, km=4, rates={"metal": 36.0}, finished_pickups=10,
                    completion_pct=80, avg_rating=4.0)
    # Return them in the order X, Y, Z.
    return [x, y, z]


def test_p01_best_price_profile_ranks_z_then_y_then_x():
    """P-01: with Best Price weights the totals are Z 86.0, Y 81.5, X 80.0."""
    # Ask for the Best Price profile by name.
    result = rank_dealers(_dealers_x_y_z(), make_listing(), profile="best_price")
    # The order of ids is Z (3), Y (2), X (1).
    assert [r.dealer_id for r in result.results] == [3, 2, 1]
    # The totals match the hand calculation.
    assert [r.score for r in result.results] == pytest.approx([86.0, 81.5, 80.0], abs=TOLERANCE)
    # The result names the profile that was used.
    assert result.profile == "best_price"


def test_p01_best_price_is_the_default_profile():
    """P-01: with no profile named, the result is the same as Best Price."""
    # Search without naming a profile.
    default = rank_dealers(_dealers_x_y_z(), make_listing())
    # Search with Best Price named.
    named = rank_dealers(_dealers_x_y_z(), make_listing(), profile="best_price")
    # Same order.
    assert [r.dealer_id for r in default.results] == [r.dealer_id for r in named.results]
    # Same scores.
    assert [r.score for r in default.results] == [r.score for r in named.results]


def test_p02_nearest_and_trusted_profile_ranks_y_then_z_then_x():
    """P-02: with Nearest and Trusted weights the totals are Y 87.0, Z 78.0, X 60.0."""
    # Ask for the Nearest and Trusted profile by name.
    result = rank_dealers(_dealers_x_y_z(), make_listing(), profile="nearest_trusted")
    # The order of ids is Y (2), Z (3), X (1).
    assert [r.dealer_id for r in result.results] == [2, 3, 1]
    # The totals match the hand calculation.
    assert [r.score for r in result.results] == pytest.approx([87.0, 78.0, 60.0], abs=TOLERANCE)
    # The result names the profile that was used.
    assert result.profile == "nearest_trusted"


def test_the_two_profiles_give_a_different_first_place():
    """The Theme 2 comparison: the same search, two profiles, a different winner."""
    # Run the same search under both profiles.
    best_price = rank_dealers(_dealers_x_y_z(), make_listing(), profile="best_price")
    # The second profile.
    trusted = rank_dealers(_dealers_x_y_z(), make_listing(), profile="nearest_trusted")
    # Best Price puts Z first.
    assert best_price.results[0].dealer_id == 3
    # Nearest and Trusted puts Y first.
    assert trusted.results[0].dealer_id == 2
    # The same three dealers appear in both lists.
    assert {r.dealer_id for r in best_price.results} == {r.dealer_id for r in trusted.results}


def test_the_profile_changes_the_points_but_not_who_is_eligible():
    """Filters do not depend on the profile: both searches see the same dealers."""
    # Run the same search under both profiles.
    best_price = rank_dealers(_dealers_x_y_z(), make_listing(), profile="best_price")
    # The second profile.
    trusted = rank_dealers(_dealers_x_y_z(), make_listing(), profile="nearest_trusted")
    # Same number of eligible dealers.
    assert best_price.eligible_count == trusted.eligible_count == 3
    # Nobody was removed in either search.
    assert best_price.removed.total == trusted.removed.total == 0


def test_points_of_each_factor_follow_the_profile_weights():
    """Dealer Y under Nearest and Trusted: price 12, availability 15, reliability 28.5, distance 31.5."""
    # Run the search under Nearest and Trusted.
    result = rank_dealers(_dealers_x_y_z(), make_listing(), profile="nearest_trusted")
    # Dealer Y is first.
    y = result.results[0]
    # Check that this is dealer Y.
    assert y.dealer_id == 2
    # Price points: 20 x 60 / 100 = 12 (rate 24 is 60 percent of 40).
    assert y.breakdown.price == pytest.approx(12.0, abs=TOLERANCE)
    # Availability points: 15 x 100 / 100 = 15.
    assert y.breakdown.availability == pytest.approx(15.0, abs=TOLERANCE)
    # Reliability points: 30 x 95 / 100 = 28.5.
    assert y.breakdown.reliability == pytest.approx(28.5, abs=TOLERANCE)
    # Distance points: 35 x 90 / 100 = 31.5 (1 km of a 10 km search).
    assert y.breakdown.distance == pytest.approx(31.5, abs=TOLERANCE)