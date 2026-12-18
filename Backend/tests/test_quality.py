"""
test_quality.py  -  Gate 4 B1 as an automatic test: the ranking agrees with the
independent brute-force reference on the whole fixed query set.
"""

import pytest

from scripts.quality_check import build_queries, measure


@pytest.mark.parametrize("profile", ["best_price", "nearest_trusted"])
def test_every_returned_dealer_is_relevant_and_matches_the_reference(profile):
    rows, summary = measure(profile)
    assert summary["queries"] == len(build_queries()) == 24
    assert summary["queries_with_results"] >= 20            # the query set is not mostly empty
    assert summary["precision_at_10"] == 1.0                # nobody irrelevant in any top ten
    assert summary["same_set"] == summary["queries"]
    assert summary["same_order"] == summary["queries"]
    assert all(r["returned"] <= 10 for r in rows)
