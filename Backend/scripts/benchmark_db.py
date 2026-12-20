"""
benchmark_db.py  -  Gate 3 evidence B1: query time at three dataset sizes,
                    with and without an index, shown as a table.

WHAT IT MEASURES
    The time of the real search query (Ananya's repository.fetch_candidates): "load
    the dealers that accept this category and sit inside the seller's rough
    location box, with each dealer's latest rate and reliability figures".
    That is the query that uses the three search indexes:
        IDX-1  dealer_materials (category_id, dealer_id)   dealers of a category
        IDX-2  dealer_rates     (dealer_id, category_id, effective_at)   latest price
        IDX-3  dealers          (latitude, longitude)      the rough location box

HOW
    For each size (100, 1,000 and 10,000 dealers):
      1. create a fresh database "punarchakra_bench" from the db/*.sql files,
      2. fill it with synthetic dealers (scripts/generate_test_data.py), each with a
         few rate-history rows,
      3. time the query WITH the indexes (median of 5 runs),
      4. drop IDX-1, IDX-2 and IDX-3 and time it again WITHOUT them,
      5. print what the database says it does (EXPLAIN) for the dealers table.

IMPORTANT
    * The data is SYNTHETIC. Write "synthetic test data" in the report.
    * The times depend on your computer and database. Record YOUR numbers, and the
      computer and database version you used. Do not copy anybody else's numbers.
    * The script deletes and re-creates ONLY the database "punarchakra_bench".

RUN (from the backend folder):
    python -m scripts.benchmark_db
    The MySQL server is read from TEST_DATABASE_SERVER, default
        mysql+pymysql://root:@localhost:3306
"""

import os
import random
import statistics
import time
from datetime import date

from sqlalchemy import create_engine, text

from app import config
from sqlalchemy.engine import make_url

from app.repository import repository as core
from app.db_setup import run_schema
from scripts.generate_test_data import (HUBBALLI_LAT, HUBBALLI_LON, KM_PER_DEGREE_LAT,
                                        generate_dealers)

SERVER_URL = os.getenv("TEST_DATABASE_SERVER", "mysql+pymysql://root:@localhost:3306")
BENCH_DB = "punarchakra_bench"
SIZES = (100, 1000, 10000)
RUNS = 5
SEARCH_KM = 5          # a small search area: the box then covers only a part of the dealers
SPREAD_KM = 100        # the synthetic dealers are spread over a 200 km x 200 km area


def load_dataset(conn, n):
    """Fill the empty bench database with n synthetic dealers (metal accepted by every dealer)."""
    rng = random.Random(7)
    dealers = generate_dealers(n)
    conn.execute(text("INSERT INTO users (name,email,password_hash,role) VALUES (:n,:e,'x','DEALER')"),
                 [{"n": f"d{i}", "e": f"d{i}@bench.in"} for i in range(1, n + 1)])
    metal = conn.execute(text("SELECT category_id FROM categories WHERE LOWER(name)='metal'")).scalar()
    rows, rates, mats = [], [], []
    conn.execute(text("UPDATE users SET role = 'DEALER'"))
    for d in dealers:
        # Spread the dealers over a wide area so that a 5 km search sees only a small part.
        lat = HUBBALLI_LAT + rng.uniform(-SPREAD_KM, SPREAD_KM) / KM_PER_DEGREE_LAT
        lon = HUBBALLI_LON + rng.uniform(-SPREAD_KM, SPREAD_KM) / KM_PER_DEGREE_LAT
        rows.append({"u": d.dealer_id, "b": f"Dealer {d.dealer_id}", "la": round(lat, 6), "lo": round(lon, 6),
                     "r": d.service_radius_km, "c": d.capacity_kg})
        mats.append({"d": d.dealer_id, "c": metal})
        rates.append({"d": d.dealer_id, "c": metal, "r": round(rng.uniform(25, 45), 2)})
    conn.execute(text("""INSERT INTO dealers (user_id,business_name,latitude,longitude,service_radius_km,
                         daily_capacity_kg,is_verified) VALUES (:u,:b,:la,:lo,:r,:c,0)"""), rows)
    conn.execute(text("INSERT INTO dealer_materials (dealer_id,category_id) VALUES (:d,:c)"), mats)
    conn.execute(text("INSERT INTO dealer_rates (dealer_id,category_id,price_per_kg) VALUES (:d,:c,:r)"), rates)
    return metal


def drop_search_indexes(conn):
    """Remove the three search indexes (Ananya's idx_dealers_lat_lon, idx_dm_category_dealer and
    idx_rates_cat_price). A foreign key that depends on an index is dropped first (the foreign
    keys are not needed for the timing, only the indexes are being compared)."""
    conn.execute(text("ALTER TABLE dealer_materials DROP FOREIGN KEY fk_dm_category"))
    conn.execute(text("DROP INDEX idx_dm_category_dealer ON dealer_materials"))
    conn.execute(text("DROP INDEX idx_rates_cat_price ON dealer_rates"))
    conn.execute(text("DROP INDEX idx_dealers_lat_lon ON dealers"))


def time_query(conn, category_id):
    """Median milliseconds of the real search query, and the number of dealers it returned."""
    samples, found = [], 0
    for _ in range(RUNS):
        start = time.perf_counter()
        found = len(core.fetch_candidates(category_id, HUBBALLI_LAT, HUBBALLI_LON, SEARCH_KM))
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples), found


def explain_box(conn):
    """What the database does for the location-box part: which index, how many rows it reads."""
    lat_d = SEARCH_KM / 111.195
    row = conn.execute(text("""EXPLAIN SELECT dealer_id FROM dealers
        WHERE latitude BETWEEN :a AND :b AND longitude BETWEEN :c AND :d"""),
        {"a": HUBBALLI_LAT - lat_d, "b": HUBBALLI_LAT + lat_d,
         "c": HUBBALLI_LON - lat_d, "d": HUBBALLI_LON + lat_d}).mappings().first()
    return f"type={row['type']}, key={row['key']}, rows read={row['rows']}"


def main():
    print(f"Search: {SEARCH_KM} km around Hubballi, metal. Dealers spread over {2 * SPREAD_KM} x {2 * SPREAD_KM} km.")
    print(f"{'Dealers':>8} {'Rows returned':>14} {'With index (ms)':>16} {'Without index (ms)':>19} {'Speed-up':>9}")
    notes = []
    for n in SIZES:
        run_schema(BENCH_DB, url=SERVER_URL)
        parts = make_url(SERVER_URL)                 # Ananya's repository reads the DB_* variables
        os.environ.update(DB_HOST=parts.host or "localhost", DB_PORT=str(parts.port or 3306),
                          DB_USER=parts.username or "root", DB_PASSWORD=parts.password or "", DB_NAME=BENCH_DB)
        engine = create_engine(f"{SERVER_URL}/{BENCH_DB}", future=True)
        with engine.begin() as conn:
            metal = load_dataset(conn, n)
        with engine.connect() as conn:
            conn.execute(text("ANALYZE TABLE dealers, dealer_materials, dealer_rates"))
            with_ms, found = time_query(conn, metal)
            with_plan = explain_box(conn)
        with engine.begin() as conn:
            drop_search_indexes(conn)
            conn.execute(text("ANALYZE TABLE dealers, dealer_materials, dealer_rates"))
        with engine.connect() as conn:
            without_ms, _ = time_query(conn, metal)
            without_plan = explain_box(conn)
        engine.dispose()
        print(f"{n:>8} {found:>14} {with_ms:>16.2f} {without_ms:>19.2f} {without_ms / with_ms:>8.1f}x")
        notes.append(f"  {n:>6} dealers  WITH index: {with_plan}\n  {'':>14}WITHOUT:    {without_plan}")
    print("\nWhat the database does for the location box (EXPLAIN):")
    print("\n".join(notes))
    print(f"\nMedian of {RUNS} runs. SYNTHETIC data. Record your computer and database version in the report.")


if __name__ == "__main__":
    main()
