"""
test_scripts.py  -  checks for the Gate 3 helper scripts (data generator and comparison).
"""

from app.domain.models import Dealer
from scripts.compare_orderings import (PRICE_ONLY, rank_three_ways, small_case,
                                       top10_overlap, top_ids)
from scripts.generate_test_data import generate_dealers, generate_listing


def test_generator_makes_the_requested_number_of_valid_dealers():
    dealers = generate_dealers(50)
    assert len(dealers) == 50
    assert all(isinstance(d, Dealer) for d in dealers)      # every one passed validation
    assert [d.dealer_id for d in dealers] == list(range(1, 51))


def test_generator_gives_the_same_dealers_for_the_same_seed():
    a, b, c = generate_dealers(20), generate_dealers(20), generate_dealers(20, seed=7)
    assert a == b and a != c


def test_generated_data_is_usable_by_the_ranking():
    results = rank_three_ways(generate_dealers(50), generate_listing())
    assert results["best_price"].eligible_count > 0
    assert len(top_ids(results["best_price"])) <= 10


def test_small_case_orders_differ_and_match_the_hand_calculation():
    # Hand-calculated in test_ranking.py (P1, P2): best_price D1 82.5 / D2 80.5,
    # nearest_trusted D2 85.5 / D1 67.5, price only D1 100 / D2 60.
    dealers, listing = small_case()
    r = rank_three_ways(dealers, listing)
    assert top_ids(r["best_price"]) == [1, 2]
    assert top_ids(r["nearest_trusted"]) == [2, 1]
    assert top_ids(r["price_only"]) == [1, 2]
    assert r["price_only"].results[0].score == 100 and r["price_only"].results[1].score == 60
    assert top10_overlap(r["best_price"], r["nearest_trusted"]) == 2
    assert sum(PRICE_ONLY.values()) == 100
