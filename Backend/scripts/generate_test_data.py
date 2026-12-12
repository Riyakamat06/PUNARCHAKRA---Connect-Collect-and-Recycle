"""
generate_test_data.py  -  pretend ("synthetic") dealers and listings for testing.

WHY THIS FILE EXISTS
    Gate 3 needs two kinds of test data (decided in the plan):
      * about 50 dealers to check the QUALITY of the ranking result, and
      * 100, 1,000 and 10,000 dealers to measure how the TIME grows.
    Typing that many dealers by hand is impossible, so this script makes them.

IMPORTANT - HONESTY NOTE FOR THE REPORT
    Everything made here is PRETEND data. The rates, ratings and locations are
    random numbers inside sensible ranges. They are NOT real dealer data and
    must be described as "synthetic test data" in the Gate 3 document, never as
    survey or interview results.

SAME DATA EVERY TIME
    A fixed "seed" (a starting number for the random generator) is used, so
    generate_dealers(50) gives the SAME 50 dealers on every computer. That makes
    the results repeatable and checkable.

HOW A DEALER IS MADE
    * location : a random point within a 20 km box around Hubballi
    * radius   : 10 to 50 km;  capacity: 200 to 5,000 kg
    * accepts  : 3 to 5 of the five categories, each with a rate per kg
                 (rate ranges below are illustrative)
    * open days: 4 to 7 weekdays
    * history  : 0 to 60 finished pickups; completion 60 to 100 percent;
                 a rating 2.5 to 5.0 (none if the dealer has under 3 pickups)
    * verified : about 30 percent of dealers
"""

import random
from datetime import date

from app import config
from app.domain.models import Dealer, Listing

HUBBALLI_LAT, HUBBALLI_LON = 15.3647, 75.1240
KM_PER_DEGREE_LAT = 111.1949

# Illustrative rate ranges in rupees per kg (NOT real market data).
RATE_RANGE = {"metal": (25, 45), "wood": (3, 8), "e-waste": (15, 60),
              "glass": (1, 4), "plastic": (8, 20)}

DEFAULT_SEED = 42


def generate_dealers(n, seed=DEFAULT_SEED):
    """Return a list of n pretend Dealer objects (same list for the same seed)."""
    rng = random.Random(seed)
    dealers = []
    for dealer_id in range(1, n + 1):
        # A random spot within a 20 km box around Hubballi.
        lat = HUBBALLI_LAT + rng.uniform(-20, 20) / KM_PER_DEGREE_LAT
        lon = HUBBALLI_LON + rng.uniform(-20, 20) / KM_PER_DEGREE_LAT

        accepted = rng.sample(config.CATEGORIES, k=rng.randint(3, 5))
        rates = {c: round(rng.uniform(*RATE_RANGE[c]), 2) for c in accepted}

        pickups = rng.randint(0, 60)
        has_rating = pickups >= config.NEW_DEALER_PICKUPS
        dealers.append(Dealer(
            dealer_id=dealer_id,
            lat=lat, lon=lon,
            service_radius_km=rng.randint(10, 50),
            capacity_kg=rng.randint(200, 5000),
            is_verified=rng.random() < 0.30,
            rates=rates,
            open_days=frozenset(rng.sample(range(7), k=rng.randint(4, 7))),
            finished_pickups=pickups,
            completion_pct=round(rng.uniform(60, 100), 1),
            avg_rating=round(rng.uniform(2.5, 5.0), 1) if has_rating else None,
        ))
    return dealers


def generate_listing(category="metal", weight_kg=100, search_km=25,
                     preferred_date=date(2026, 12, 7)):
    """A standard seller query: 100 kg of metal at Hubballi, search 25 km, Monday 7 Dec 2026."""
    return Listing(category=category, weight_kg=weight_kg, lat=HUBBALLI_LAT,
                   lon=HUBBALLI_LON, search_km=search_km,
                   preferred_date=preferred_date)


if __name__ == "__main__":
    # Quick look:  python -m scripts.generate_test_data
    sample = generate_dealers(5)
    for d in sample:
        print(d.dealer_id, dict(d.rates), "verified" if d.is_verified else "-",
              f"radius {d.service_radius_km} km", f"pickups {d.finished_pickups}")
