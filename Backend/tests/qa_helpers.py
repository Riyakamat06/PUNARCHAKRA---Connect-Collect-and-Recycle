"""
qa_helpers.py  -  Engine 4 (Testing and Validation)  -  shared helpers for the QA tests.

WHAT THIS FILE DOES
    It builds small, predictable Dealer and Listing objects, so every test file
    can say "a dealer 6 km away with capacity 150" in one line.

WHY A SEPARATE HELPER FILE
    Engine 2 has its own helper (factories.py). Engine 4 must test independently,
    so these helpers are written separately and only use the public data classes.

HOW DISTANCE WORKS HERE
    Every dealer is placed due NORTH of the seller's pin. For a north-south move,
    the distance in km is exactly (change in latitude) x (km per degree).
    So pin_north(6) gives a pin that is 6 km from the base pin.

THE FILE NAME DOES NOT START WITH "test_", so pytest does not run it as a test.
"""

# Import date so the seller's preferred pickup date can be created.
from datetime import date

# Import the two classes that the ranking code receives as input.
from app.domain.models import Dealer, Listing

# Kilometres in one degree of latitude = earth radius (6371 km) x pi / 180.
KM_PER_DEGREE_LAT = 6371.0 * 3.141592653589793 / 180

# The seller's pin used in every test (near Hubballi).
BASE_LAT = 15.36
# Longitude of the seller's pin.
BASE_LON = 75.12

# A Monday (weekday number 0): Monday 14 December 2026.
MONDAY = date(2026, 12, 14)
# A Sunday (weekday number 6): Sunday 13 December 2026.
SUNDAY = date(2026, 12, 13)


def pin_north(km):
    """Return (lat, lon) of a point exactly `km` kilometres north of the seller."""
    # Move north by km / km-per-degree degrees of latitude; longitude stays the same.
    return (BASE_LAT + km / KM_PER_DEGREE_LAT, BASE_LON)


def make_listing(category="metal", weight_kg=200, search_km=10, preferred_date=MONDAY):
    """Build the seller's listing. Defaults: 200 kg of metal, 10 km search, on a Monday."""
    # Create and return the listing at the base pin with the given values.
    return Listing(category=category, weight_kg=weight_kg, lat=BASE_LAT, lon=BASE_LON,
                   search_km=search_km, preferred_date=preferred_date)


def make_dealer(dealer_id, km=1, rates=None, service_radius_km=20, capacity_kg=500,
                is_verified=False, open_days=None, finished_pickups=10,
                completion_pct=90, avg_rating=4.5):
    """Build one dealer `km` kilometres north of the seller, with safe default values."""
    # Work out the dealer's map pin from the wanted distance.
    lat, lon = pin_north(km)
    # If no rates are given, the dealer buys metal at 30 rupees per kg.
    if rates is None:
        # Set the default rate table.
        rates = {"metal": 30.0}
    # If no open days are given, the dealer works every day of the week.
    if open_days is None:
        # Weekdays 0 (Monday) to 6 (Sunday).
        open_days = frozenset(range(7))
    # Create and return the dealer with all the values.
    return Dealer(dealer_id=dealer_id, lat=lat, lon=lon,
                  service_radius_km=service_radius_km, capacity_kg=capacity_kg,
                  is_verified=is_verified, rates=rates, open_days=open_days,
                  finished_pickups=finished_pickups, completion_pct=completion_pct,
                  avg_rating=avg_rating)