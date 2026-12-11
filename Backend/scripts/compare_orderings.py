"""
compare_orderings.py  -  Gate 3 evidence B2: two orderings compared.

WHAT IT SHOWS
    The same dealers are ranked under the two profiles decided by the team:
        best_price       (default)  price 40, availability 25, reliability 20, distance 15
        nearest_trusted             price 20, availability 15, reliability 30, distance 35
    A third column, "price only" (price weight 100), is added as a simple baseline
    so the reader can see what the weights change.

    PART 1  A small case with 2 dealers. The numbers can be checked by hand (the
            working is in tests/test_ranking.py, scenarios P1 and P2), and the
            two profiles give DIFFERENT first places - that is the proof that
            the weights really change the result.
    PART 2  The 50 pretend dealers: how many of the top 10 are the same under
            the two profiles, and which dealers change position.

RUN (from the backend folder):   python -m scripts.compare_orderings

NOTE ON "PRICE ONLY"
    The seller is SELLING scrap, so the best price is the HIGHEST rate. "Price
    only" therefore puts the highest rate first (not the lowest).
"""

from app.services.ranking_service import rank_dealers
from scripts.generate_test_data import generate_dealers, generate_listing

PRICE_ONLY = {"price": 100, "availability": 0, "reliability": 0, "distance": 0}


def rank_three_ways(dealers, listing, k=10):
    """Return {'best_price': result, 'nearest_trusted': result, 'price_only': result}."""
    return {
        "best_price": rank_dealers(dealers, listing, profile="best_price", k=k),
        "nearest_trusted": rank_dealers(dealers, listing, profile="nearest_trusted", k=k),
        "price_only": rank_dealers(dealers, listing, weights=PRICE_ONLY, k=k),
    }


def top_ids(result):
    return [item.dealer_id for item in result.results]


def top10_overlap(result_a, result_b):
    """How many dealers appear in the top 10 of BOTH orderings."""
    return len(set(top_ids(result_a)) & set(top_ids(result_b)))


def print_table(title, results):
    print(f"\n{title}")
    print(f"{'Rank':<6}{'Best price':<22}{'Nearest and trusted':<24}{'Price only':<14}")
    longest = max(len(r.results) for r in results.values())
    for i in range(longest):
        cells = []
        for name in ("best_price", "nearest_trusted", "price_only"):
            rows = results[name].results
            cells.append(f"D{rows[i].dealer_id} ({rows[i].score:.2f})" if i < len(rows) else "-")
        print(f"{i + 1:<6}{cells[0]:<22}{cells[1]:<24}{cells[2]:<14}")


def small_case():
    """The 2-dealer case that can be verified by hand (see test_ranking.py P1, P2)."""
    from tests.factories import make_dealer, make_listing
    dealers = [
        make_dealer(1, dist_km=5, rate=50),                                    # X: high rate, new
        make_dealer(2, dist_km=1, rate=30, pickups=10, completion=90, rating=4.5),  # Y: near, reliable
    ]
    return dealers, make_listing()


def main():
    # PART 1 - small case, checkable by hand.
    dealers, listing = small_case()
    results = rank_three_ways(dealers, listing)
    print_table("PART 1 - small case (D1: Rs50, 5 km, new dealer | D2: Rs30, 1 km, reliability 90)", results)
    print("Hand check: best_price D1 82.5, D2 80.5 | nearest_trusted D1 67.5, D2 85.5 | price only D1 100, D2 60")

    # PART 2 - 50 pretend dealers.
    dealers = generate_dealers(50)
    listing = generate_listing()
    results = rank_three_ways(dealers, listing)
    print_table("PART 2 - 50 synthetic dealers, 100 kg metal, search 25 km", results)
    eligible = results["best_price"].eligible_count
    print(f"\nDealers that passed the hard filters: {eligible} of 50")
    print(f"Same dealers in the top 10 (best price vs nearest and trusted): "
          f"{top10_overlap(results['best_price'], results['nearest_trusted'])} of "
          f"{min(10, eligible)}")
    print(f"Same dealer in first place: "
          f"{top_ids(results['best_price'])[:1] == top_ids(results['nearest_trusted'])[:1]}")
    print("\nNote: all dealers here are SYNTHETIC test data, not real dealers.")


if __name__ == "__main__":
    main()
