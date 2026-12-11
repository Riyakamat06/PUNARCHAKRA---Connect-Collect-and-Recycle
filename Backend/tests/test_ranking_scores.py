"""
test_ranking_scores.py  -  Engine 4 (Testing and Validation)  -  ranking score tests.

WHAT THIS FILE CHECKS
    After the hard filters, every eligible dealer gets four factor scores
    (price, availability, reliability, distance), each from 0 to 100, and a total.
    These tests check:
        R-01  price score
        R-02  distance score
        R-03  availability score
        R-04  reliability score (including the "new dealer" rule)
        R-05  a full ranking of three dealers (Best Price profile)
    and extra rules around the ranking:
        only the top 10 are shown, an empty result is not an error,
        soft warnings (BR-21, BR-22), custom weights, wrong weights are refused,
        the hand-made min-heap gives the same top 10 as a full sort.

WHERE THE EXPECTED RESULTS COME FROM
    From the project rules and docs/ranking-test-list.md (calculated by hand),
    NOT from running the program.

THE RULES USED
    price         = dealer rate / highest eligible rate x 100
    distance      = 100 x (1 - distance / search distance)
    availability  = 100 if the dealer works on the weekday of the preferred date, else 0
    reliability   = 0.5 x completion% + 0.5 x (rating x 20); fewer than 3 pickups = 50
    total         = sum of (weight x factor score) / 100
    Best Price weights: price 40, availability 25, reliability 20, distance 15.

HOW TO RUN
    From the Backend folder:   python -m pytest tests/test_ranking_scores.py -q
"""

# Import the random module to make repeatable pretend dealers.
import random

# Import pytest for approximate number checks and parametrized tests.
import pytest

# Import the error classes that the code should raise for wrong input.
from app.errors import InvalidRequest, WeightsInvalid
# Import the ranking function and the small score functions under test.
from app.services.ranking_service import (availability_score, distance_score,
                                          price_score, rank_dealers,
                                          reliability_score)
# Import the helpers that build test dealers and listings.
from tests.qa_helpers import MONDAY, SUNDAY, make_dealer, make_listing

# Allowed difference when comparing decimal numbers.
TOLERANCE = 0.01


# ---------------------------------------------------------------------------
# R-01  price score
# ---------------------------------------------------------------------------

def test_r01_price_score_is_rate_as_a_percentage_of_the_best_rate():
    """R-01: rates 40, 30 and 20 against the best rate 40 give 100, 75 and 50."""
    # The best rate on offer is worth 100 points.
    assert price_score(40, 40) == pytest.approx(100, abs=TOLERANCE)
    # A rate of 30 is 75 percent of 40.
    assert price_score(30, 40) == pytest.approx(75, abs=TOLERANCE)
    # A rate of 20 is 50 percent of 40.
    assert price_score(20, 40) == pytest.approx(50, abs=TOLERANCE)


def test_r01_price_points_in_a_search_use_the_highest_eligible_rate():
    """R-01: with Best Price weights (price 40) the points are 40, 30 and 20."""
    # Three dealers that differ only in their rate.
    dealers = [make_dealer(1, km=5, rates={"metal": 40.0}),
               make_dealer(2, km=5, rates={"metal": 30.0}),
               make_dealer(3, km=5, rates={"metal": 20.0})]
    # Run the search.
    result = rank_dealers(dealers, make_listing())
    # Map each dealer id to the price points it received.
    points = {r.dealer_id: r.breakdown.price for r in result.results}
    # Price points are 40 x score / 100, so 40, 30 and 20.
    assert points[1] == pytest.approx(40, abs=TOLERANCE)
    # Second dealer.
    assert points[2] == pytest.approx(30, abs=TOLERANCE)
    # Third dealer.
    assert points[3] == pytest.approx(20, abs=TOLERANCE)


def test_price_is_compared_only_among_eligible_dealers():
    """The highest rate counts only if that dealer passed the hard filters."""
    # A dealer with a very high rate but too small a capacity (will be removed).
    removed = make_dealer(1, km=2, rates={"metal": 100.0}, capacity_kg=50)
    # An eligible dealer with rate 30.
    stays = make_dealer(2, km=2, rates={"metal": 30.0})
    # Run the search.
    result = rank_dealers([removed, stays], make_listing(weight_kg=200))
    # Only one dealer is left.
    assert len(result.results) == 1
    # The remaining dealer is the best eligible rate, so it gets full price points (40).
    assert result.results[0].breakdown.price == pytest.approx(40, abs=TOLERANCE)


# ---------------------------------------------------------------------------
# R-02  distance score
# ---------------------------------------------------------------------------

def test_r02_distance_score_falls_in_a_straight_line():
    """R-02: with a 10 km search, 0 / 2 / 5 / 10 km give 100 / 80 / 50 / 0."""
    # At the seller's door the score is 100.
    assert distance_score(0, 10) == pytest.approx(100, abs=TOLERANCE)
    # At 2 km (a fifth of the way) the score is 80.
    assert distance_score(2, 10) == pytest.approx(80, abs=TOLERANCE)
    # Halfway the score is 50.
    assert distance_score(5, 10) == pytest.approx(50, abs=TOLERANCE)
    # On the search limit the score is 0.
    assert distance_score(10, 10) == pytest.approx(0, abs=TOLERANCE)


# ---------------------------------------------------------------------------
# R-03  availability score
# ---------------------------------------------------------------------------

def test_r03_availability_is_100_on_a_working_day_and_0_otherwise():
    """R-03: Monday is weekday 0, Sunday is weekday 6."""
    # A dealer who works only on Monday.
    monday_dealer = make_dealer(1, open_days=frozenset({0}))
    # A dealer who works only on Tuesday and Wednesday.
    midweek_dealer = make_dealer(2, open_days=frozenset({1, 2}))
    # A dealer who works only on Sunday.
    sunday_dealer = make_dealer(3, open_days=frozenset({6}))
    # The seller wants a Monday pickup.
    monday_listing = make_listing(preferred_date=MONDAY)
    # The seller wants a Sunday pickup.
    sunday_listing = make_listing(preferred_date=SUNDAY)
    # The Monday dealer is available on Monday.
    assert availability_score(monday_dealer, monday_listing) == 100
    # The midweek dealer is not available on Monday.
    assert availability_score(midweek_dealer, monday_listing) == 0
    # The Sunday dealer is available on Sunday.
    assert availability_score(sunday_dealer, sunday_listing) == 100
    # The Monday dealer is not available on Sunday.
    assert availability_score(monday_dealer, sunday_listing) == 0


# ---------------------------------------------------------------------------
# R-04  reliability score
# ---------------------------------------------------------------------------

def test_r04_dealer_with_fewer_than_three_pickups_gets_50():
    """R-04: a new dealer gets 50, even with a perfect record so far."""
    # Two finished pickups, 100 percent completion, rating 5.
    dealer = make_dealer(1, finished_pickups=2, completion_pct=100, avg_rating=5.0)
    # The score is the neutral 50.
    assert reliability_score(dealer) == 50


def test_r04_dealer_with_exactly_three_pickups_uses_the_formula():
    """R-04 boundary: 3 pickups is no longer 'new'. Completion 80, rating 4.0 gives 80."""
    # Three finished pickups, 80 percent completion, rating 4.0 (= 80 points).
    dealer = make_dealer(1, finished_pickups=3, completion_pct=80, avg_rating=4.0)
    # Half of 80 plus half of 80 is 80.
    assert reliability_score(dealer) == pytest.approx(80, abs=TOLERANCE)


def test_r04_formula_mixes_completion_and_rating_half_and_half():
    """R-04: completion 60 and rating 3.0 (= 60 points) give 60; completion 100 and rating 2.0 give 70."""
    # Both halves equal 60.
    even = make_dealer(1, finished_pickups=10, completion_pct=60, avg_rating=3.0)
    # The two halves differ: 0.5 x 100 + 0.5 x 40 = 70.
    uneven = make_dealer(2, finished_pickups=10, completion_pct=100, avg_rating=2.0)
    # First dealer.
    assert reliability_score(even) == pytest.approx(60, abs=TOLERANCE)
    # Second dealer.
    assert reliability_score(uneven) == pytest.approx(70, abs=TOLERANCE)


def test_r04_assumption_no_rating_yet_counts_as_50_for_the_rating_half():
    """PENDING CONFIRMATION with Riya: 3+ pickups, no rating, completion 80 gives 65."""
    # Three pickups, 80 percent completion, but nobody has rated the dealer yet.
    dealer = make_dealer(1, finished_pickups=3, completion_pct=80, avg_rating=None)
    # 0.5 x 80 + 0.5 x 50 = 65.
    assert reliability_score(dealer) == pytest.approx(65, abs=TOLERANCE)


# ---------------------------------------------------------------------------
# R-05  full ranking of three dealers (Best Price)
# ---------------------------------------------------------------------------

def _dealers_a_b_c():
    """Dealers A, B and C from docs/ranking-test-list.md (section 2)."""
    # A: rate 36, 2 km, works every day, reliability 90.
    a = make_dealer(1, km=2, rates={"metal": 36.0}, finished_pickups=10,
                    completion_pct=90, avg_rating=4.5)
    # B: rate 40 (highest), 6 km, does NOT work on Monday, reliability 80.
    b = make_dealer(2, km=6, rates={"metal": 40.0}, open_days=frozenset({1, 2, 3, 4}),
                    finished_pickups=20, completion_pct=80, avg_rating=4.0)
    # C: rate 38, 4 km, works every day, new dealer so reliability 50.
    c = make_dealer(3, km=4, rates={"metal": 38.0}, finished_pickups=2)
    # Return them in this order.
    return [a, b, c]


def test_r05_three_dealers_are_ranked_a_then_c_then_b():
    """R-05: hand-calculated totals are A 91.0, C 82.0, B 62.0."""
    # Run the search for 200 kg of metal on a Monday, default (Best Price) profile.
    result = rank_dealers(_dealers_a_b_c(), make_listing())
    # The order of dealer ids must be A (1), C (3), B (2).
    assert [r.dealer_id for r in result.results] == [1, 3, 2]
    # The ranks are numbered 1, 2, 3.
    assert [r.rank for r in result.results] == [1, 2, 3]
    # The totals are 91.0, 82.0 and 62.0.
    assert [r.score for r in result.results] == pytest.approx([91.0, 82.0, 62.0], abs=TOLERANCE)
    # Everyone is eligible and nobody was removed.
    assert result.eligible_count == 3
    # The removal counts are all zero.
    assert result.removed.total == 0


def test_r05_points_of_each_factor_add_up_to_the_total():
    """R-05: dealer A gets price 36, availability 25, reliability 18, distance 12."""
    # Run the search.
    result = rank_dealers(_dealers_a_b_c(), make_listing())
    # Dealer A is first.
    first = result.results[0]
    # Check that this is dealer A.
    assert first.dealer_id == 1
    # Price points: 40 x 90 / 100 = 36.
    assert first.breakdown.price == pytest.approx(36, abs=TOLERANCE)
    # Availability points: 25 x 100 / 100 = 25.
    assert first.breakdown.availability == pytest.approx(25, abs=TOLERANCE)
    # Reliability points: 20 x 90 / 100 = 18.
    assert first.breakdown.reliability == pytest.approx(18, abs=TOLERANCE)
    # Distance points: 15 x 80 / 100 = 12.
    assert first.breakdown.distance == pytest.approx(12, abs=TOLERANCE)
    # The four parts add up to the total of 91.
    total = (first.breakdown.price + first.breakdown.availability
             + first.breakdown.reliability + first.breakdown.distance)
    # Compare the sum with the score.
    assert total == pytest.approx(first.score, abs=TOLERANCE)


def test_r05_each_result_shows_distance_rate_and_reliability():
    """R-05: the screen needs distance, rate and reliability for each dealer."""
    # Run the search.
    result = rank_dealers(_dealers_a_b_c(), make_listing())
    # Look at the results by dealer id.
    by_id = {r.dealer_id: r for r in result.results}
    # Dealer A is 2 km away.
    assert by_id[1].distance_km == pytest.approx(2, abs=TOLERANCE)
    # Dealer B is 6 km away.
    assert by_id[2].distance_km == pytest.approx(6, abs=TOLERANCE)
    # Dealer C is 4 km away.
    assert by_id[3].distance_km == pytest.approx(4, abs=TOLERANCE)
    # The rates are shown as given.
    assert (by_id[1].rate, by_id[2].rate, by_id[3].rate) == (36.0, 40.0, 38.0)
    # The reliability values are 90, 80 and 50.
    assert (by_id[1].reliability, by_id[2].reliability, by_id[3].reliability) == (90, 80, 50)


def test_default_profile_is_best_price():
    """The default profile is Best Price when none is given."""
    # Run the search without naming a profile.
    result = rank_dealers(_dealers_a_b_c(), make_listing())
    # The result says which profile was used.
    assert result.profile == "best_price"


def test_verified_badge_does_not_raise_the_score():
    """Verification only shows a badge; two otherwise equal dealers score the same."""
    # Two dealers that are identical except for the verified flag.
    plain = make_dealer(1, km=3, is_verified=False)
    # The verified one.
    verified = make_dealer(2, km=3, is_verified=True)
    # Run a metal search (verification is not required for metal).
    result = rank_dealers([plain, verified], make_listing())
    # Both scores are equal.
    assert result.results[0].score == result.results[1].score
    # The badge flag is shown for the verified dealer.
    assert {r.dealer_id: r.verified for r in result.results} == {1: False, 2: True}


# ---------------------------------------------------------------------------
# Extra: top 10, empty result, warnings
# ---------------------------------------------------------------------------

def _fifteen_dealers():
    """Fifteen dealers that differ only in rate: dealer i has rate 10 + i."""
    # Build dealers with ids 1 to 15 and rates 11 to 25.
    return [make_dealer(i, km=3, rates={"metal": 10.0 + i}) for i in range(1, 16)]


def test_only_the_top_ten_dealers_are_shown():
    """15 eligible dealers: 10 are returned, best first, and the screen can say 'best 10 of 15'."""
    # Run the search with the default k of 10.
    result = rank_dealers(_fifteen_dealers(), make_listing())
    # Ten results.
    assert len(result.results) == 10
    # All fifteen were eligible.
    assert result.eligible_count == 15
    # The "more than top 10" flag is on.
    assert result.more_than_top_k is True
    # The highest rates win: dealers 15 down to 6.
    assert [r.dealer_id for r in result.results] == list(range(15, 5, -1))
    # The ranks are 1 to 10.
    assert [r.rank for r in result.results] == list(range(1, 11))
    # The scores never go up from one rank to the next.
    scores = [r.score for r in result.results]
    # Compare the list with its sorted copy.
    assert scores == sorted(scores, reverse=True)


def test_k_can_be_changed():
    """Asking for the top 3 returns exactly 3."""
    # Run the search with k = 3.
    result = rank_dealers(_fifteen_dealers(), make_listing(), k=3)
    # Dealers 15, 14 and 13.
    assert [r.dealer_id for r in result.results] == [15, 14, 13]


def test_exactly_ten_eligible_dealers_shows_all_without_the_more_flag():
    """10 eligible dealers: all 10 shown and the 'more than top 10' flag stays off."""
    # Ten dealers with different rates.
    dealers = [make_dealer(i, km=3, rates={"metal": 10.0 + i}) for i in range(1, 11)]
    # Run the search.
    result = rank_dealers(dealers, make_listing())
    # Ten results.
    assert len(result.results) == 10
    # The flag is off.
    assert result.more_than_top_k is False


def test_no_dealers_at_all_is_an_empty_result_not_an_error():
    """An empty dealer list is a valid answer."""
    # Run the search with nobody.
    result = rank_dealers([], make_listing())
    # No results.
    assert result.results == []
    # The 'no dealer found' flag is on.
    assert result.no_dealer_found is True
    # Nothing was removed either.
    assert result.removed.total == 0


def test_br22_warns_when_fewer_than_three_dealers_match():
    """BR-22: 1 or 2 eligible dealers give a FEW_DEALERS warning; 3 give none."""
    # One eligible dealer.
    one = rank_dealers([make_dealer(1, km=3)], make_listing())
    # Two eligible dealers.
    two = rank_dealers([make_dealer(1, km=3), make_dealer(2, km=4)], make_listing())
    # Three eligible dealers.
    three = rank_dealers([make_dealer(i, km=3) for i in (1, 2, 3)], make_listing())
    # Collect the warning codes for each search.
    codes = lambda res: [w.code for w in res.warnings]
    # One dealer: warning.
    assert "FEW_DEALERS" in codes(one)
    # Two dealers: warning.
    assert "FEW_DEALERS" in codes(two)
    # Three dealers: no warning.
    assert "FEW_DEALERS" not in codes(three)
    # The warning never removes anyone from the list.
    assert len(one.results) == 1


def test_br21_warns_about_dealers_with_reliability_below_50():
    """BR-21: reliability 30 gives LOW_RELIABILITY; exactly 50 does not."""
    # Reliability = 0.5 x 20 + 0.5 x (2.0 x 20) = 30.
    weak = make_dealer(1, km=3, finished_pickups=10, completion_pct=20, avg_rating=2.0)
    # Reliability = 0.5 x 50 + 0.5 x (2.5 x 20) = 50, exactly on the line.
    border = make_dealer(2, km=3, finished_pickups=10, completion_pct=50, avg_rating=2.5)
    # Two more normal dealers so the 'few dealers' warning does not interfere.
    filler = [make_dealer(3, km=3), make_dealer(4, km=3)]
    # Search including the weak dealer.
    with_weak = rank_dealers([weak] + filler, make_listing())
    # Search including the border dealer.
    with_border = rank_dealers([border] + filler, make_listing())
    # The weak dealer triggers the warning.
    assert "LOW_RELIABILITY" in [w.code for w in with_weak.warnings]
    # The weak dealer is still listed (a warning never blocks).
    assert any(r.dealer_id == 1 and r.low_reliability for r in with_weak.results)
    # Reliability exactly 50 is not low.
    assert "LOW_RELIABILITY" not in [w.code for w in with_border.warnings]


# ---------------------------------------------------------------------------
# Extra: weights
# ---------------------------------------------------------------------------

def test_weights_given_by_the_caller_replace_the_profile():
    """Weights read from the ranking_weights table: price only means highest rate wins."""
    # Three dealers with different rates and very different distances.
    dealers = [make_dealer(1, km=1, rates={"metal": 20.0}),
               make_dealer(2, km=9, rates={"metal": 40.0}),
               make_dealer(3, km=5, rates={"metal": 30.0})]
    # All 100 points go to price.
    only_price = {"price": 100, "availability": 0, "reliability": 0, "distance": 0}
    # Run the search with these weights.
    result = rank_dealers(dealers, make_listing(), weights=only_price)
    # Order by rate: 40, 30, 20 means dealers 2, 3, 1.
    assert [r.dealer_id for r in result.results] == [2, 3, 1]


def test_same_weights_as_the_profile_give_the_same_result():
    """Passing the Best Price numbers by hand must match the named profile."""
    # The Best Price weights written out.
    same = {"price": 40, "availability": 25, "reliability": 20, "distance": 15}
    # Search with the named profile.
    by_name = rank_dealers(_dealers_a_b_c(), make_listing())
    # Search with the numbers.
    by_numbers = rank_dealers(_dealers_a_b_c(), make_listing(), weights=same)
    # Same order.
    assert [r.dealer_id for r in by_name.results] == [r.dealer_id for r in by_numbers.results]
    # Same scores.
    assert [r.score for r in by_name.results] == [r.score for r in by_numbers.results]


@pytest.mark.parametrize("bad_weights", [
    {"price": 40, "availability": 25, "reliability": 20, "distance": 14},   # adds up to 99
    {"price": 40, "availability": 25, "reliability": 20, "distance": 16},   # adds up to 101
    {"price": -10, "availability": 60, "reliability": 30, "distance": 20},  # one negative weight
    {"price": 50, "availability": 25, "reliability": 25},                   # distance missing
    {"price": 40, "availability": 20, "reliability": 20, "distance": 10, "colour": 10},  # extra factor
])
def test_wrong_weights_are_refused(bad_weights):
    """Weights must be zero or more, name all four factors and add up to 100."""
    # The search must refuse to run.
    with pytest.raises(WeightsInvalid):
        # Try to rank with the bad weights.
        rank_dealers([make_dealer(1)], make_listing(), weights=bad_weights)


def test_unknown_profile_name_is_refused():
    """A profile name that does not exist is an invalid request."""
    # The search must refuse to run.
    with pytest.raises(InvalidRequest):
        # Try an unknown profile.
        rank_dealers([make_dealer(1)], make_listing(), profile="cheapest_ever")


@pytest.mark.parametrize("bad_k", [0, -1])
def test_k_must_be_at_least_one(bad_k):
    """Asking for zero or fewer results is an invalid request."""
    # The search must refuse to run.
    with pytest.raises(InvalidRequest):
        # Try a bad k.
        rank_dealers([make_dealer(1)], make_listing(), k=bad_k)


# ---------------------------------------------------------------------------
# Extra: the hand-made min-heap against a full sort
# ---------------------------------------------------------------------------

def test_heap_top_ten_equals_a_full_sort_for_50_pretend_dealers():
    """RK-12: the top 10 from the min-heap must equal 'score everyone, sort, take 10'."""
    # A random generator with a fixed seed, so the test is repeatable.
    rng = random.Random(42)
    # The list of pretend dealers.
    dealers = []
    # The listing everyone is scored for (Monday, 10 km search).
    listing = make_listing()
    # Build 50 dealers with varied values.
    for dealer_id in range(1, 51):
        # Distance between 0.5 and 9.5 km, to 3 decimals.
        km = round(rng.uniform(0.5, 9.5), 3)
        # Rate between 10 and 50.
        rate = round(rng.uniform(10, 50), 2)
        # Each weekday is open with probability one half.
        days = frozenset(d for d in range(7) if rng.random() < 0.5)
        # Pickup history, completion and rating.
        pickups = rng.randint(0, 30)
        # Completion percent.
        completion = round(rng.uniform(0, 100), 1)
        # Rating between 1 and 5.
        rating = round(rng.uniform(1, 5), 2)
        # Create the dealer.
        dealers.append(make_dealer(dealer_id, km=km, rates={"metal": rate}, open_days=days,
                                   finished_pickups=pickups, completion_pct=completion,
                                   avg_rating=rating))
    # Highest rate among all (everyone is eligible here).
    best_rate = max(d.rates["metal"] for d in dealers)
    # The reference list: (score, dealer id), calculated here from the project rules.
    reference = []
    # Score every dealer by hand.
    for d in dealers:
        # Distance in km from the dealer's own pin (north of the base pin).
        dist = round((d.lat - listing.lat) * 6371.0 * 3.141592653589793 / 180, 3)
        # Price points.
        price = 40 * (d.rates["metal"] / best_rate * 100) / 100
        # Availability points.
        avail = 25 * (100 if 0 in d.open_days else 0) / 100
        # Reliability score by the rule.
        if d.finished_pickups < 3:
            # New dealer.
            rel = 50.0
        else:
            # Half completion, half rating x 20.
            rel = 0.5 * d.completion_pct + 0.5 * d.avg_rating * 20
        # Reliability points.
        rel_pts = 20 * rel / 100
        # Distance points.
        dist_pts = 15 * (100 * (1 - dist / 10)) / 100
        # Total score.
        reference.append((price + avail + rel_pts + dist_pts, d.dealer_id))
    # Sort best first and keep the first ten ids.
    expected_ids = [dealer_id for _, dealer_id in sorted(reference, reverse=True)[:10]]
    # Run the real ranking.
    result = rank_dealers(dealers, listing)
    # The ids must match, in the same order.
    assert [r.dealer_id for r in result.results] == expected_ids