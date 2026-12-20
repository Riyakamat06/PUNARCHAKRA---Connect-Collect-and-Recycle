"""
test_distance_regression.py - Engine 4 (Testing)

DEF-001 regression test. A dealer that is exactly 10 km away was once measured as
slightly more than 10 km, so a 10 km search wrongly removed the dealer.
Riya (Engine 2) gave a reproducible case on 20 Dec 2026: seller at (15.3647, 75.1240),
dealer at (15.454632182141447, 75.1240). The raw haversine distance is 10.0000024 km.
The rule says a value exactly on the limit is kept, so after rounding to 3 decimals
the dealer must be accepted at a 10 km search distance.
The expected result comes from the rule, not from the program output.
"""

# replace() copies a dataclass and changes only the named fields.
from dataclasses import replace
# The Listing class from the domain model.
from app.domain.models import Listing
# The function under test.
from app.services.ranking_service import rank_dealers
# The shared test helpers (a Monday date and the default rates).
from tests.qa_helpers import MONDAY, make_dealer

# Seller pin from Riya's case.
SELLER_LAT, SELLER_LON = 15.3647, 75.1240
# Dealer pin from Riya's case (about 10 km north of the seller).
DEALER_LAT, DEALER_LON = 15.454632182141447, 75.1240


def test_def001_dealer_at_10_km_by_rounding_is_accepted_at_10_km_search():
    """DEF-001: the dealer is accepted at a 10 km search distance."""
    # Build a normal dealer, then move it to the pin from Riya's case.
    base = make_dealer(1, km=1, service_radius_km=20)
    # Copy the dealer and change only its map pin.
    dealer = replace(base, lat=DEALER_LAT, lon=DEALER_LON)
    # A 200 kg metal listing at the seller pin with a 10 km search distance.
    listing = Listing(category="metal", weight_kg=200, lat=SELLER_LAT, lon=SELLER_LON,
                      search_km=10, preferred_date=MONDAY)
    # Run the search.
    result = rank_dealers([dealer], listing)
    # The dealer is eligible.
    assert result.eligible_count == 1
    # No dealer was removed by the distance filter.
    assert result.removed.distance == 0