"""
test_hard_filters.py  -  Engine 4 (Testing and Validation)  -  hard filter tests.

WHAT THIS FILE CHECKS
    Before any scoring, the search must remove dealers who cannot do the job:
        H-01  dealer does not accept the material
        H-02  listing is outside the dealer's own service radius
        H-03  dealer is farther than the seller's search distance
        H-04  dealer capacity is less than the listing weight
        H-05  e-waste goes to verified dealers only
        H-06  values exactly ON the limit are allowed
    It also checks the removal counts (which filter removed how many dealers).

WHERE THE EXPECTED RESULTS COME FROM
    From the project rules and docs/ranking-test-list.md, not from the program output.

BASE SETUP (same as the test list)
    Listing: 200 kg of metal, search distance 10 km.
    Dealer : metal rate 30, service radius 20 km, capacity 500 kg, not verified.

HOW TO RUN
    From the Backend folder:   python -m pytest tests/test_hard_filters.py -q
"""

# Import the function that filters and ranks dealers (the code under test).
from app.services.ranking_service import rank_dealers
# Import the helpers that build test dealers and listings.
from tests.qa_helpers import make_dealer, make_listing


def test_h01_dealer_without_the_material_is_removed():
    """H-01: a dealer with no rate for the category does not accept it."""
    # A dealer that only buys wood, while the seller sells metal.
    dealer = make_dealer(1, km=3, rates={"wood": 25.0})
    # Run the search.
    result = rank_dealers([dealer], make_listing())
    # Nobody is eligible.
    assert result.eligible_count == 0
    # The dealer was removed by the material filter.
    assert result.removed.material == 1
    # The result list is empty.
    assert result.results == []
    # The "no dealer found" flag is on.
    assert result.no_dealer_found is True


def test_h02_dealer_outside_its_own_service_radius_is_removed():
    """H-02: the dealer is 6 km away but only travels 5 km."""
    # Dealer 6 km away with a 5 km service radius (search distance is 10 km).
    dealer = make_dealer(1, km=6, service_radius_km=5)
    # Run the search.
    result = rank_dealers([dealer], make_listing())
    # Removed by the distance filter.
    assert result.removed.distance == 1
    # Nobody is eligible.
    assert result.eligible_count == 0


def test_h03_dealer_farther_than_search_distance_is_removed():
    """H-03: the dealer would travel 20 km, but the seller searches only 10 km."""
    # Dealer 12 km away, radius 20 km, so only the seller's limit stops it.
    dealer = make_dealer(1, km=12, service_radius_km=20)
    # Run the search with the 10 km search distance.
    result = rank_dealers([dealer], make_listing(search_km=10))
    # Removed by the distance filter.
    assert result.removed.distance == 1
    # Nobody is eligible.
    assert result.eligible_count == 0


def test_h04_dealer_with_too_little_capacity_is_removed():
    """H-04: the dealer can take 150 kg but the listing is 200 kg."""
    # Dealer close by, with capacity 150 kg.
    dealer = make_dealer(1, km=2, capacity_kg=150)
    # Run the search for 200 kg.
    result = rank_dealers([dealer], make_listing(weight_kg=200))
    # Removed by the capacity filter.
    assert result.removed.capacity == 1
    # Nobody is eligible.
    assert result.eligible_count == 0


def test_h05_unverified_dealer_removed_for_ewaste_verified_dealer_stays():
    """H-05: e-waste is handled by verified dealers only."""
    # Two nearby dealers that both buy e-waste: one unverified, one verified.
    unverified = make_dealer(1, km=3, rates={"e-waste": 50.0}, is_verified=False)
    # The verified dealer has the higher id on purpose.
    verified = make_dealer(2, km=3, rates={"e-waste": 50.0}, is_verified=True)
    # Run an e-waste search.
    result = rank_dealers([unverified, verified], make_listing(category="e-waste"))
    # One dealer was removed by the verification filter.
    assert result.removed.verification == 1
    # One dealer is still eligible.
    assert result.eligible_count == 1
    # The dealer shown is the verified one.
    assert result.results[0].dealer_id == 2
    # The result carries the Verified badge flag.
    assert result.results[0].verified is True


def test_h05_unverified_dealer_stays_for_metal():
    """H-05 (other side): the verified-only rule applies to e-waste, not metal."""
    # An unverified dealer that buys metal.
    dealer = make_dealer(1, km=3, is_verified=False)
    # Run a metal search.
    result = rank_dealers([dealer], make_listing(category="metal"))
    # Nobody was removed by the verification filter.
    assert result.removed.verification == 0
    # The dealer is eligible.
    assert result.eligible_count == 1


def test_h06_values_exactly_on_the_limits_are_allowed():
    """H-06: exactly 10 km, radius exactly 10 km, capacity exactly 200 kg stay."""
    # Dealer exactly 10 km away, radius exactly 10 km, capacity exactly 200 kg.
    dealer = make_dealer(1, km=10, service_radius_km=10, capacity_kg=200)
    # Run the search for 200 kg within 10 km.
    result = rank_dealers([dealer], make_listing(weight_kg=200, search_km=10))
    # The dealer is eligible.
    assert result.eligible_count == 1
    # Nothing was removed.
    assert result.removed.total == 0
    # The dealer appears in the result.
    assert result.results[0].dealer_id == 1


def test_just_over_the_distance_limit_is_removed():
    """Boundary: 10.01 km is just over the 10 km limit."""
    # Dealer 10.01 km away, with a large service radius.
    dealer = make_dealer(1, km=10.01, service_radius_km=20)
    # Run the search with the 10 km limit.
    result = rank_dealers([dealer], make_listing(search_km=10))
    # Removed by the distance filter.
    assert result.removed.distance == 1


def test_just_under_the_capacity_limit_is_removed():
    """Boundary: capacity 199.99 kg is just below the 200 kg listing."""
    # Dealer close by with capacity 199.99 kg.
    dealer = make_dealer(1, km=2, capacity_kg=199.99)
    # Run the search for 200 kg.
    result = rank_dealers([dealer], make_listing(weight_kg=200))
    # Removed by the capacity filter.
    assert result.removed.capacity == 1


def test_dealer_failing_two_filters_is_counted_under_the_first_one_only():
    """A dealer with the wrong material AND too far is counted under material only."""
    # Dealer buys only wood and is 15 km away (beyond the 10 km search).
    dealer = make_dealer(1, km=15, rates={"wood": 25.0})
    # Run a metal search.
    result = rank_dealers([dealer], make_listing())
    # Counted once, under material (the first filter).
    assert result.removed.material == 1
    # Not counted again under distance.
    assert result.removed.distance == 0
    # The total is 1, not 2.
    assert result.removed.total == 1


def test_removal_counts_add_up_for_every_filter():
    """Four dealers each fail a different filter; the fifth is eligible."""
    # Fails the material filter (buys wood only).
    no_material = make_dealer(1, km=2, rates={"wood": 25.0}, is_verified=True)
    # Fails the distance filter (15 km away, search is 10 km).
    too_far = make_dealer(2, km=15, rates={"e-waste": 50.0}, is_verified=True)
    # Fails the capacity filter (capacity 100 kg).
    too_small = make_dealer(3, km=2, rates={"e-waste": 50.0}, capacity_kg=100,
                            is_verified=True)
    # Fails the verification filter (e-waste but not verified).
    not_verified = make_dealer(4, km=2, rates={"e-waste": 50.0}, is_verified=False)
    # Passes every filter.
    good = make_dealer(5, km=2, rates={"e-waste": 50.0}, is_verified=True)
    # Run an e-waste search with all five dealers.
    result = rank_dealers([no_material, too_far, too_small, not_verified, good],
                          make_listing(category="e-waste"))
    # One dealer removed by each filter.
    assert (result.removed.material, result.removed.distance,
            result.removed.capacity, result.removed.verification) == (1, 1, 1, 1)
    # The total removed is 4.
    assert result.removed.total == 4
    # One dealer is eligible.
    assert result.eligible_count == 1
    # That dealer is number 5.
    assert result.results[0].dealer_id == 5