"""
quality_check.py  -  Gate 4 evidence B1: result quality measured on a FIXED query set,
                     relevant results in the top ten.

THE IDEA
    A fixed set of 24 seller queries (see QUERIES below) is run against 300 synthetic
    dealers. For every query the real ranking (rank_dealers) is compared with an
    INDEPENDENT REFERENCE written in this file in the simplest possible way:
    plain loops, its own distance formula, a full sort of ALL dealers, no heap and
    no code from app/services. If the clever code and the simple code agree, the
    clever code is right.

TWO NUMBERS ARE REPORTED
    1. Relevant results in the top ten ("precision at 10")
         A returned dealer is RELEVANT when it truly satisfies the seller's hard
         requirements, judged by the reference: it accepts the material, it is
         within BOTH the seller's search distance and its own radius, it has enough
         capacity, and it is verified when the listing is e-waste.
         precision@10 = relevant dealers among the returned / dealers returned.
    2. Agreement with the reference
         The returned top ten has the same dealers as the reference top ten (set
         match), and in the same order (order match).

WHAT THIS DOES NOT PROVE (say this in the report)
    It checks that the code follows the agreed rules correctly. It does not measure
    whether real sellers like the ranking: there is no human judgement here, and the
    data is synthetic. That needs the dealer and seller interviews.

RUN (from the backend folder):   python -m scripts.quality_check
"""

from datetime import date
from math import asin, cos, radians, sin, sqrt

from app import config
from app.domain.models import Listing
from app.services.ranking_service import rank_dealers
from scripts.generate_test_data import HUBBALLI_LAT, HUBBALLI_LON, generate_dealers

N_DEALERS = 300
TOP_K = 10

# The fixed query set: 24 queries = 4 categories x 3 weights x 2 search distances.
# (glass is left out because the generator gives it a very low rate, e-waste is kept to
#  exercise the verified-dealer rule.)  Preferred dates alternate Monday / Saturday.
CATEGORIES = ("metal", "e-waste", "plastic", "wood")
WEIGHTS = (30, 150, 600)
SEARCH_KM = (8, 25)
PICKUP_DAYS = (date(2026, 12, 14), date(2026, 12, 19))      # a Monday and a Saturday


def build_queries():
    queries = []
    for i, (category, weight, km) in enumerate(
            (c, w, k) for c in CATEGORIES for w in WEIGHTS for k in SEARCH_KM):
        queries.append(Listing(category=category, weight_kg=weight, lat=HUBBALLI_LAT, lon=HUBBALLI_LON,
                               search_km=km, preferred_date=PICKUP_DAYS[i % 2]))
    return queries


# ---------------------------------------------------------------------------
# The independent reference (deliberately simple)
# ---------------------------------------------------------------------------

def _km(lat1, lon1, lat2, lon2):
    """Great-circle distance written out again (not imported from app/services)."""
    p1, p2 = radians(lat1), radians(lat2)
    a = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(a))


def reference_is_relevant(dealer, listing, distance):
    return (listing.category in dealer.rates
            and distance <= listing.search_km
            and distance <= dealer.service_radius_km
            and dealer.capacity_kg >= listing.weight_kg
            and (listing.category != "e-waste" or dealer.is_verified))


def reference_rank(dealers, listing, weights, k=TOP_K):
    """Rank by brute force: score everybody, sort everybody, cut the list at k."""
    scored = []
    relevant_dealers = []
    for d in dealers:
        dist = round(_km(listing.lat, listing.lon, d.lat, d.lon), 3)
        if reference_is_relevant(d, listing, dist):
            relevant_dealers.append((d, dist))
    if not relevant_dealers:
        return [], 0
    best_rate = max(d.rates[listing.category] for d, _ in relevant_dealers)
    for d, dist in relevant_dealers:
        price = d.rates[listing.category] / best_rate * 100
        availability = 100 if listing.preferred_date.weekday() in d.open_days else 0
        if d.finished_pickups < 3:
            reliability = 50
        else:
            rating = 50 if d.avg_rating is None else d.avg_rating * 20
            reliability = 0.5 * d.completion_pct + 0.5 * rating
        distance = 100 * (1 - dist / listing.search_km)
        score = round((weights["price"] * price + weights["availability"] * availability
                       + weights["reliability"] * reliability + weights["distance"] * distance) / 100, 4)
        scored.append((-score, -round(reliability, 4), dist, d.dealer_id))   # sort ascending = best first
    scored.sort()
    return [s[3] for s in scored[:k]], len(scored)


# ---------------------------------------------------------------------------
# The measurement
# ---------------------------------------------------------------------------

def measure(profile="best_price", n_dealers=N_DEALERS):
    """Run every fixed query. Returns (rows, summary)."""
    dealers = generate_dealers(n_dealers)
    by_id = {d.dealer_id: d for d in dealers}
    weights = config.WEIGHT_PROFILES[profile]
    rows = []
    for number, listing in enumerate(build_queries(), start=1):
        result = rank_dealers(dealers, listing, profile=profile, k=TOP_K)
        returned = [r.dealer_id for r in result.results]
        reference, eligible = reference_rank(dealers, listing, weights)

        relevant = sum(
            1 for dealer_id in returned
            if reference_is_relevant(by_id[dealer_id], listing, round(_km(
                listing.lat, listing.lon, by_id[dealer_id].lat, by_id[dealer_id].lon), 3)))
        rows.append({"query": number, "category": listing.category, "weight": listing.weight_kg,
                     "km": listing.search_km, "eligible": eligible, "returned": len(returned),
                     "relevant": relevant, "same_set": set(returned) == set(reference),
                     "same_order": returned == reference})
    returned_total = sum(r["returned"] for r in rows)
    summary = {
        "queries": len(rows),
        "queries_with_results": sum(1 for r in rows if r["returned"]),
        "precision_at_10": sum(r["relevant"] for r in rows) / returned_total if returned_total else 0.0,
        "same_set": sum(r["same_set"] for r in rows),
        "same_order": sum(r["same_order"] for r in rows),
    }
    return rows, summary


def main():
    for profile in ("best_price", "nearest_trusted"):
        rows, s = measure(profile)
        print(f"\nProfile: {profile}   ({N_DEALERS} synthetic dealers, {s['queries']} fixed queries)")
        print(f"{'Q':>3} {'category':<9} {'kg':>4} {'km':>3} {'eligible':>9} {'returned':>9} {'relevant':>9}  set  order")
        for r in rows:
            print(f"{r['query']:>3} {r['category']:<9} {r['weight']:>4} {r['km']:>3} {r['eligible']:>9} "
                  f"{r['returned']:>9} {r['relevant']:>9}  {'yes' if r['same_set'] else 'NO':<4} "
                  f"{'yes' if r['same_order'] else 'NO'}")
        print(f"\nQueries with at least one result: {s['queries_with_results']} of {s['queries']}")
        print(f"Relevant results in the top ten (precision at 10): {s['precision_at_10'] * 100:.1f}%")
        print(f"Same top-ten dealers as the reference: {s['same_set']} of {s['queries']}")
        print(f"Same order as the reference:           {s['same_order']} of {s['queries']}")
    print("\nSYNTHETIC data. This checks rule-following, not seller satisfaction.")


if __name__ == "__main__":
    main()
