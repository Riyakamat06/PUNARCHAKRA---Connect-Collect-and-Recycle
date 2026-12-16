"""
test_validation.py  -  Engine 4 (Testing and Validation)  -  input checks, error contract, heap.

WHAT THIS FILE CHECKS
    1. INPUT CHECKS: a listing or a dealer with wrong values is refused AT ONCE, with a
       named error, and values exactly on the limits are accepted.
         listing weight  : above 0 and at most 1000 kg      (provisional limit)
         search distance : 1 to 50 km                       (fixed)
         category        : metal, wood, e-waste, glass, plastic
         map pin         : latitude -90 to 90, longitude -180 to 180
         dealer          : radius and capacity above 0, rates above 0 for valid categories,
                           open days 0 to 6, pickups 0 or more, completion 0 to 100, rating 1 to 5
    2. ERROR CONTRACT: every error has a code and an HTTP status that the screens (Engine 3)
       will read: 400 wrong input, 403 role not allowed, 409 rule or state conflict.
       The error body has the shape {success, code, message, details}.
    3. SEARCH RESULT AS DATA: SearchResult.to_dict() is what the screens receive.
    4. HAND-MADE MIN-HEAP: size rules and "keeps only the best k".

WHERE THE EXPECTED RESULTS COME FROM
    From the project rules and the interface contract (error codes and HTTP meaning),
    not from the program output.

HOW TO RUN
    From the Backend folder:   python -m pytest tests/test_validation.py -q
"""

# Import json to prove that a result can be sent to the screens as JSON.
import json
# Import random for the repeatable heap test.
import random
# Import the error that a frozen object raises when someone tries to change it.
from dataclasses import FrozenInstanceError

# Import pytest for parametrized tests and for checking errors.
import pytest

# Import the data classes whose input checks are tested.
from app.domain.models import Dealer, Listing
# Import every error class of the Logic engine.
from app.errors import (DomainError, InvalidCategory, InvalidDealerData, InvalidLocation,
                        InvalidRadius, InvalidRequest, InvalidTransition, InvalidWeight,
                        RoleNotAllowed, WeightsInvalid)
# Import the hand-made min-heap.
from app.services.min_heap import MinHeap
# Import the ranking function (its result is converted to a dictionary below).
from app.services.ranking_service import rank_dealers
# Import the helpers that build test dealers and listings.
from tests.qa_helpers import BASE_LAT, BASE_LON, MONDAY, make_dealer, make_listing


def _listing(**changes):
    """A valid listing (200 kg of metal, 10 km) with some values replaced."""
    # Start from valid values.
    values = dict(category="metal", weight_kg=200, lat=BASE_LAT, lon=BASE_LON,
                  search_km=10, preferred_date=MONDAY)
    # Replace the values the test wants to change.
    values.update(changes)
    # Build the listing (this is where the input checks run).
    return Listing(**values)


# ---------------------------------------------------------------------------
# 1a. Listing input checks
# ---------------------------------------------------------------------------

def test_listing_values_exactly_on_the_limits_are_accepted():
    """Boundaries that must be ALLOWED: 0.01 and 1000 kg, 1 and 50 km, pins on the edge."""
    # Smallest weight above zero.
    _listing(weight_kg=0.01)
    # Largest allowed weight.
    _listing(weight_kg=1000)
    # Smallest search distance.
    _listing(search_km=1)
    # Largest search distance.
    _listing(search_km=50)
    # Pins on the edges of the map.
    _listing(lat=90, lon=180)
    # The other two edges.
    _listing(lat=-90, lon=-180)


@pytest.mark.parametrize("category", ["metal", "wood", "e-waste", "glass", "plastic"])
def test_all_five_categories_are_accepted(category):
    """The system has exactly five scrap categories."""
    # Building the listing must not raise anything.
    assert _listing(category=category).category == category


@pytest.mark.parametrize("weight", [0, -1, 1000.01, 5000])
def test_listing_weight_outside_the_limit_is_refused(weight):
    """Weight must be above 0 and at most 1000 kg."""
    # The listing must be refused.
    with pytest.raises(InvalidWeight):
        # Try the bad weight.
        _listing(weight_kg=weight)


@pytest.mark.parametrize("km", [0.99, 0, -5, 50.01])
def test_search_distance_outside_1_to_50_km_is_refused(km):
    """Search distance must be 1 to 50 km."""
    # The listing must be refused.
    with pytest.raises(InvalidRadius):
        # Try the bad distance.
        _listing(search_km=km)


@pytest.mark.parametrize("category", ["paper", "", "Metal", "E-Waste"])
def test_unknown_category_is_refused_names_are_case_sensitive(category):
    """Only the five exact category names are valid."""
    # The listing must be refused.
    with pytest.raises(InvalidCategory):
        # Try the bad category.
        _listing(category=category)


@pytest.mark.parametrize("lat, lon", [(91, 75), (-91, 75), (15, 181), (15, -181)])
def test_listing_pin_outside_the_map_is_refused(lat, lon):
    """Latitude must be -90 to 90 and longitude -180 to 180."""
    # The listing must be refused.
    with pytest.raises(InvalidLocation):
        # Try the bad pin.
        _listing(lat=lat, lon=lon)


def test_listing_error_carries_the_bad_value_and_the_limit_in_its_message():
    """The error tells the user what was wrong, so the screen can show it."""
    # Try a weight of zero.
    with pytest.raises(InvalidWeight) as caught:
        # Build the bad listing.
        _listing(weight_kg=0)
    # The details contain the value that was refused.
    assert caught.value.details == {"weight_kg": 0}
    # The message names the limit.
    assert "1000" in caught.value.message
    # Try a search distance of 51.
    with pytest.raises(InvalidRadius) as caught:
        # Build the bad listing.
        _listing(search_km=51)
    # The details contain the value that was refused.
    assert caught.value.details == {"search_km": 51}
    # The message names the allowed range.
    assert "1 to 50" in caught.value.message


def test_a_listing_cannot_be_changed_after_it_is_created():
    """Listings are read-only, so no function can change one by accident."""
    # Build a valid listing.
    listing = _listing()
    # Changing a value must fail.
    with pytest.raises(FrozenInstanceError):
        # Try to change the weight.
        listing.weight_kg = 5


# ---------------------------------------------------------------------------
# 1b. Dealer input checks
# ---------------------------------------------------------------------------

def test_dealer_values_exactly_on_the_limits_are_accepted():
    """Boundaries that must be ALLOWED for a dealer."""
    # Rating 1 and 5, completion 0 and 100, no pickups yet.
    make_dealer(1, finished_pickups=0, completion_pct=0, avg_rating=1)
    # The other edge of each range.
    make_dealer(2, finished_pickups=50, completion_pct=100, avg_rating=5)
    # A dealer with no rating yet is allowed.
    make_dealer(3, avg_rating=None)
    # A dealer who works all seven days (0 = Monday to 6 = Sunday).
    make_dealer(4, open_days=frozenset(range(7)))


@pytest.mark.parametrize("changes", [
    {"service_radius_km": 0},                  # radius must be above 0
    {"service_radius_km": -1},                 # negative radius
    {"capacity_kg": 0},                        # capacity must be above 0
    {"capacity_kg": -10},                      # negative capacity
    {"rates": {"metal": 0}},                   # a rate must be above 0
    {"rates": {"metal": -5}},                  # negative rate
    {"rates": {"paper": 5.0}},                 # rate for a category that does not exist
    {"open_days": frozenset({7})},             # weekday numbers are 0 to 6
    {"open_days": frozenset({-1})},            # negative weekday
    {"finished_pickups": -1},                  # pickups cannot be negative
    {"completion_pct": -0.1},                  # completion below 0 percent
    {"completion_pct": 100.1},                 # completion above 100 percent
    {"avg_rating": 0.9},                       # rating below 1
    {"avg_rating": 5.1},                       # rating above 5
])
def test_wrong_dealer_data_is_refused(changes):
    """Each wrong value must be refused with InvalidDealerData."""
    # The dealer must be refused.
    with pytest.raises(InvalidDealerData):
        # Try the bad value.
        make_dealer(1, **changes)


@pytest.mark.parametrize("lat, lon", [(91, 75), (-91, 75), (15, 181), (15, -181)])
def test_dealer_pin_outside_the_map_is_refused(lat, lon):
    """A dealer's pin must also be a real place on the map."""
    # The dealer must be refused.
    with pytest.raises(InvalidDealerData):
        # Build a dealer directly with the bad pin.
        Dealer(dealer_id=1, lat=lat, lon=lon, service_radius_km=20, capacity_kg=500,
               is_verified=False, rates={"metal": 30.0}, open_days=frozenset(range(7)))


def test_dealer_error_says_which_dealer_was_wrong():
    """The error carries the dealer id, so the database engine can find the bad row."""
    # Try a dealer with id 7 and radius 0.
    with pytest.raises(InvalidDealerData) as caught:
        # Build the bad dealer.
        make_dealer(7, service_radius_km=0)
    # The dealer id is in the details.
    assert caught.value.details["dealer_id"] == 7


def test_a_dealer_cannot_be_changed_after_it_is_created():
    """Dealers are read-only: no field, no rate table, and later edits of the input do not leak in."""
    # The rate table the caller keeps.
    rates = {"metal": 30.0}
    # Build the dealer from it.
    dealer = make_dealer(1, rates=rates)
    # A field cannot be assigned.
    with pytest.raises(FrozenInstanceError):
        # Try to change the capacity.
        dealer.capacity_kg = 1
    # The rate table of the dealer cannot be edited.
    with pytest.raises(TypeError):
        # Try to change the rate.
        dealer.rates["metal"] = 99.0
    # Changing the caller's own table afterwards does not change the dealer.
    rates["metal"] = 99.0
    # The dealer still has the original rate.
    assert dealer.rates["metal"] == 30.0


# ---------------------------------------------------------------------------
# 2. The error contract with the screens
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("error_class, code, status", [
    (DomainError, "DOMAIN_ERROR", 400),
    (InvalidRadius, "INVALID_RADIUS", 400),
    (InvalidWeight, "INVALID_WEIGHT", 400),
    (InvalidCategory, "INVALID_CATEGORY", 400),
    (InvalidLocation, "INVALID_LOCATION", 400),
    (InvalidDealerData, "INVALID_DEALER_DATA", 400),
    (InvalidRequest, "INVALID_REQUEST", 400),
    (WeightsInvalid, "WEIGHTS_INVALID", 400),
    (RoleNotAllowed, "ROLE_NOT_ALLOWED", 403),
    (InvalidTransition, "INVALID_TRANSITION", 409),
])
def test_every_error_has_the_agreed_code_and_http_status(error_class, code, status):
    """400 = wrong input, 403 = role not allowed, 409 = rule or state conflict."""
    # The code that the screens read.
    assert error_class.code == code
    # The HTTP status that the server sends.
    assert error_class.http_status == status


@pytest.mark.parametrize("error_class", [
    InvalidRadius, InvalidWeight, InvalidCategory, InvalidLocation, InvalidDealerData,
    InvalidRequest, WeightsInvalid, RoleNotAllowed, InvalidTransition,
])
def test_every_error_can_be_caught_as_a_domain_error(error_class):
    """The server catches one base class, so every error must belong to it."""
    # Catching the base class must catch this error.
    with pytest.raises(DomainError):
        # Raise the error.
        raise error_class("something is wrong")


def test_a_listing_error_is_a_domain_error():
    """A bad listing raises a DomainError, never a plain crash."""
    # The base class must catch it.
    with pytest.raises(DomainError):
        # Build a bad listing.
        _listing(weight_kg=0)


def test_error_body_has_the_standard_shape():
    """The body is {success, code, message, details}, as in the interface contract."""
    # Make an error with some details.
    error = InvalidWeight("Weight is wrong.", weight_kg=0)
    # The body for the screens.
    assert error.to_dict() == {"success": False, "code": "INVALID_WEIGHT",
                               "message": "Weight is wrong.", "details": {"weight_kg": 0}}


def test_error_body_without_details_has_an_empty_details_object():
    """No details means an empty dictionary, not a missing key."""
    # Make an error with no details.
    body = RoleNotAllowed("Not your request.").to_dict()
    # The details key exists and is empty.
    assert body["details"] == {}
    # The success flag is false.
    assert body["success"] is False


# ---------------------------------------------------------------------------
# 3. SearchResult.to_dict() for the screens
# ---------------------------------------------------------------------------

def _three_dealers():
    """Three eligible dealers with different rates."""
    # Rates 30, 36 and 24 at different distances.
    return [make_dealer(1, km=2, rates={"metal": 30.0}),
            make_dealer(2, km=4, rates={"metal": 36.0}),
            make_dealer(3, km=6, rates={"metal": 24.0})]


def test_search_result_dictionary_has_everything_the_screen_needs():
    """to_dict() must contain the list, the counts, the warnings and the two screen flags."""
    # Run a search and convert the result.
    body = rank_dealers(_three_dealers(), make_listing()).to_dict()
    # The top-level keys.
    assert set(body) == {"results", "eligible_count", "removed", "warnings", "profile",
                         "no_dealer_found", "more_than_top_k"}
    # The values that describe the search.
    assert body["eligible_count"] == 3
    # The profile used.
    assert body["profile"] == "best_price"
    # The two screen flags.
    assert body["no_dealer_found"] is False
    # Only 3 dealers, so no "best 10 of N" screen.
    assert body["more_than_top_k"] is False


def test_each_result_line_has_the_fields_of_the_ranking_screen():
    """One line of the result list: rank, dealer, score, distance, rate, badge, reliability, breakdown."""
    # Run a search and convert the result.
    body = rank_dealers(_three_dealers(), make_listing()).to_dict()
    # Take the first line.
    first = body["results"][0]
    # The fields of one line.
    assert set(first) == {"rank", "dealer_id", "score", "distance_km", "rate", "verified",
                          "reliability", "low_reliability", "breakdown"}
    # The best rate wins when everything else is equal: dealer 2.
    assert first["dealer_id"] == 2
    # The first line has rank 1.
    assert first["rank"] == 1
    # The four parts of the score.
    assert set(first["breakdown"]) == {"price", "availability", "reliability", "distance"}


def test_removal_counts_in_the_dictionary_include_the_total():
    """The 'no dealer found' screen shows how many dealers each filter removed."""
    # Two dealers that fail different filters.
    dealers = [make_dealer(1, km=2, rates={"wood": 20.0}),   # wrong material
               make_dealer(2, km=15)]                         # too far
    # Run a search and convert the result.
    body = rank_dealers(dealers, make_listing()).to_dict()
    # The counts and their total.
    assert body["removed"] == {"material": 1, "distance": 1, "capacity": 0,
                               "verification": 0, "total": 2}
    # Nobody is left, so the screen shows 'no dealer found'.
    assert body["no_dealer_found"] is True
    # The result list is empty.
    assert body["results"] == []


def test_warnings_appear_in_the_dictionary_as_code_and_message():
    """One matching dealer gives the FEW_DEALERS warning as plain data."""
    # Run a search with one eligible dealer.
    body = rank_dealers([make_dealer(1, km=2)], make_listing()).to_dict()
    # One warning with a code and a message.
    assert [w["code"] for w in body["warnings"]] == ["FEW_DEALERS"]
    # The message is text.
    assert isinstance(body["warnings"][0]["message"], str)


def test_best_10_of_n_flag_is_in_the_dictionary():
    """With 12 eligible dealers the screen must say 'best 10 of 12'."""
    # Twelve dealers with different rates.
    dealers = [make_dealer(i, km=3, rates={"metal": 10.0 + i}) for i in range(1, 13)]
    # Run a search and convert the result.
    body = rank_dealers(dealers, make_listing()).to_dict()
    # Ten lines are shown.
    assert len(body["results"]) == 10
    # Twelve dealers were eligible.
    assert body["eligible_count"] == 12
    # The flag is on.
    assert body["more_than_top_k"] is True


def test_the_dictionary_can_be_sent_as_json():
    """The result must contain only plain values (no special objects), so JSON works."""
    # Run a search and convert the result.
    body = rank_dealers(_three_dealers(), make_listing()).to_dict()
    # Turn it into JSON text and back; nothing may be lost or fail.
    assert json.loads(json.dumps(body)) == body


# ---------------------------------------------------------------------------
# 4. The hand-made min-heap
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("size", [0, -1])
def test_heap_size_must_be_at_least_one(size):
    """A heap that keeps zero items makes no sense."""
    # The heap must be refused.
    with pytest.raises(ValueError):
        # Try the bad size.
        MinHeap(size)


def test_heap_length_grows_up_to_its_size_and_never_beyond():
    """len() counts the items held, and it never goes above max_size."""
    # A heap that keeps at most 3 items.
    heap = MinHeap(3)
    # It starts empty.
    assert len(heap) == 0
    # Offer five items one by one.
    for step, key in enumerate([10, 20, 30, 40, 50], start=1):
        # Offer the item.
        heap.push_top_k(key, f"item{key}")
        # The length is the number offered so far, but at most 3.
        assert len(heap) == min(step, 3)


def test_heap_keeps_the_best_and_returns_them_best_first():
    """Offer 10, 20, 30 to a heap of 3: a weaker 5 is ignored, a better 25 pushes out 10."""
    # A heap that keeps the best 3.
    heap = MinHeap(3)
    # Fill it.
    for key in (20, 10, 30):
        # Offer the item.
        heap.push_top_k(key, f"item{key}")
    # A weaker item is ignored.
    heap.push_top_k(5, "item5")
    # The best three are 30, 20, 10.
    assert [payload for _, payload in heap.best_first()] == ["item30", "item20", "item10"]
    # A better item replaces the weakest (10).
    heap.push_top_k(25, "item25")
    # The best three are now 30, 25, 20.
    assert [payload for _, payload in heap.best_first()] == ["item30", "item25", "item20"]


def test_heap_compares_tuple_keys_left_to_right():
    """The ranking key is a tuple: the first value decides, the next only on a tie."""
    # A heap that keeps the best 2.
    heap = MinHeap(2)
    # Three keys: (1, 9) is the weakest because its first value is lowest.
    for key in [(1, 9), (2, 0), (2, 5)]:
        # Offer the item.
        heap.push_top_k(key, key)
    # The best two are (2, 5) then (2, 0).
    assert [key for key, _ in heap.best_first()] == [(2, 5), (2, 0)]


def test_heap_of_size_one_keeps_only_the_single_best():
    """With size 1 the heap is just 'the best so far'."""
    # A heap that keeps 1 item.
    heap = MinHeap(1)
    # Offer a few items.
    for key in (4, 9, 2, 7):
        # Offer the item.
        heap.push_top_k(key, key)
    # Only 9 remains.
    assert [key for key, _ in heap.best_first()] == [9]


def test_heap_top_10_of_200_random_numbers_equals_a_full_sort():
    """The heap must give the same 10 numbers as 'sort everything and take the first 10'."""
    # A random generator with a fixed seed, so the test is repeatable.
    rng = random.Random(7)
    # 200 different numbers in a random order.
    numbers = rng.sample(range(1000), 200)
    # A heap that keeps the best 10.
    heap = MinHeap(10)
    # Offer every number.
    for number in numbers:
        # Offer the item.
        heap.push_top_k(number, number)
    # The expected answer, worked out by sorting.
    expected = sorted(numbers, reverse=True)[:10]
    # The heap must agree.
    assert [key for key, _ in heap.best_first()] == expected