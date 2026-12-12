"""
benchmark_ranking.py  -  how does ranking time grow with the number of dealers?

WHAT IT MEASURES
    The time rank_dealers() takes (filters + scoring + top 10) for 100, 1,000 and
    10,000 dealers, the three dataset sizes of the plan. Each size is run 5 times
    and the MEDIAN time is reported (the median ignores one unlucky slow run).

WHAT TO EXPECT (the complexity claim of the Gate 2 design)
    Filter and score is O(n) and the heap is O(n log 10), so the time should grow
    roughly in a straight line: 10 times more dealers -> about 10 times more time.
    The last column "x vs previous" shows this. If it is close to 10, the claim
    holds on your computer.

IMPORTANT - WHAT THIS IS AND IS NOT
    * It measures the ranking CODE in memory (Python only).
    * It is NOT the database query time with and without an index. That is the
      separate B1 measurement on MySQL and needs the database to exist.
    * The times depend on your computer. Record the numbers YOU get when you run
      it, and write the computer used (for example "GitHub Codespace, 2 cores").
      Do not copy numbers from anyone else's machine into your report.

RUN (from the backend folder):   python -m scripts.benchmark_ranking
"""

import statistics
import time

from app.services.ranking_service import rank_dealers
from scripts.generate_test_data import generate_dealers, generate_listing

SIZES = (100, 1000, 10000)
RUNS = 5


def time_ranking(dealers, listing, runs=RUNS):
    """Median seconds for one rank_dealers() call over `runs` repeats."""
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        rank_dealers(dealers, listing)
        samples.append(time.perf_counter() - start)
    return statistics.median(samples)


def main():
    listing = generate_listing()
    print(f"{'Dealers':>8}  {'Eligible':>9}  {'Median time (ms)':>17}  {'x vs previous':>14}")
    previous = None
    for n in SIZES:
        dealers = generate_dealers(n)
        eligible = rank_dealers(dealers, listing).eligible_count
        seconds = time_ranking(dealers, listing)
        ratio = f"{seconds / previous:.1f}" if previous else "-"
        print(f"{n:>8}  {eligible:>9}  {seconds * 1000:>17.2f}  {ratio:>14}")
        previous = seconds
    print(f"\nMedian of {RUNS} runs each. Measures the ranking code only, not SQL.")


if __name__ == "__main__":
    main()
