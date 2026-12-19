"""Index benchmark for the dealer search query (Engine 1, Gate 2 evidence).

Run from the Backend folder AFTER loading dealers with generate_dealers.py:
    python -m scripts.generate_dealers --count 1000
    python -m scripts.benchmark_search

It runs the SAME query the app uses (fetch_candidates) for two search distances, first
WITH our search indexes and then WITHOUT them (IGNORE INDEX hints; nothing is dropped).
For each run it prints the EXPLAIN plan (which index MySQL chose, how many rows it
expects to read) and the median time over --runs executions.

Note: "without" only removes the 3 search indexes (idx_dealers_lat_lon,
idx_dm_category_dealer, idx_rates_cat_price). Primary keys and UNIQUE indexes stay.
Times depend on your computer; compare WITH vs WITHOUT on the same machine.
"""
import argparse
import statistics
import time

from app.repository.connection import get_connection
from app.repository.repository import build_candidates_query

SELLER_LAT, SELLER_LON = 15.3647, 75.1240
METAL = 1


def explain(cur, sql, params):
    cur.execute("EXPLAIN FORMAT=TRADITIONAL " + sql, params)
    return [{k.lower(): v for k, v in row.items()} for row in cur.fetchall()]


def timed(cur, sql, params, runs):
    cur.execute(sql, params)           # warm-up, also gives the row count
    rows = len(cur.fetchall())
    times = []
    for _ in range(runs):
        t = time.perf_counter()
        cur.execute(sql, params)
        cur.fetchall()
        times.append((time.perf_counter() - t) * 1000)
    return rows, statistics.median(times), min(times), max(times)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--km", type=float, nargs="+", default=[5, 20], help="search distances to test")
    ap.add_argument("--out", help="also write the results table to this markdown file")
    args = ap.parse_args()

    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT COUNT(*) AS n FROM dealers")
    total = cur.fetchone()["n"]
    for table in ("dealers", "dealer_materials", "dealer_rates"):
        cur.execute(f"ANALYZE TABLE {table}")
        cur.fetchall()

    print(f"Dealers in table: {total}   (category = Metal, seller pin = Hubballi, {args.runs} runs each)\n")
    table_rows = []
    for km in args.km:
        for label, ignore in (("WITH indexes", False), ("WITHOUT indexes", True)):
            sql, params = build_candidates_query(METAL, SELLER_LAT, SELLER_LON, km, ignore_indexes=ignore)
            print(f"--- {km:g} km, {label}")
            for r in explain(cur, sql, params):
                print(f"    table={r['table']!s:<12} type={r['type']!s:<7} key={r['key']!s:<24} "
                      f"rows={r['rows']!s:<7} {r['extra'] or ''}")
            found, med, lo, hi = timed(cur, sql, params, args.runs)
            print(f"    -> {found} dealers returned, median {med:.2f} ms (min {lo:.2f}, max {hi:.2f})\n")
            table_rows.append((total, km, label, found, med))
    cur.close()
    conn.close()

    lines = ["| Dealers | Search km | Indexes | Dealers returned | Median ms |", "|---|---|---|---|---|"]
    lines += [f"| {t} | {km:g} | {lab} | {n} | {ms:.2f} |" for t, km, lab, n, ms in table_rows]
    print("\n".join(lines))
    if args.out:
        with open(args.out, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n\n")
        print(f"\n(appended to {args.out})")


if __name__ == "__main__":
    main()