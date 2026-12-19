"""Pretend-dealer generator (Engine 1) for ranking-quality and index-timing tests.

Run from the Backend folder (set DB_PASSWORD first if your MySQL has one):
    python -m scripts.generate_dealers --count 100
    python -m scripts.generate_dealers --count 1000
    python -m scripts.generate_dealers --count 10000

It first deletes the dealers it made earlier (their users have an email starting
'gen_dealer_'), then creates exactly --count new ones. The same --seed always gives
the same dealers, so results can be repeated. The 10 seed dealers are never touched.

Data is pretend: dealers are spread evenly in a square of +-40 km around Hubballi.
Every dealer accepts 1-3 materials with a price near a typical rate, works 5-7 days a
week, ~60% are verified, ~95% are active. No pickup or rating history is created.
"""
import argparse
import math
import random
import time

from app.repository.connection import get_connection

CENTER_LAT, CENTER_LON = 15.3647, 75.1240      # Hubballi
SPREAD_KM = 40
PREFIX = "gen_dealer_"
WEEKDAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
# category_id: (typical price per kg, how common it is). Ids match seed_dummy_data.sql.
CATEGORIES = {1: (33.0, 40), 2: (8.0, 15), 3: (60.0, 10), 4: (6.0, 15), 5: (13.0, 20)}
BATCH = 1000


def delete_generated(cur):
    cur.execute("DELETE r FROM dealer_rates r JOIN dealers d ON d.dealer_id = r.dealer_id "
                "JOIN users u ON u.user_id = d.user_id WHERE u.email LIKE %s", (PREFIX + "%",))
    cur.execute("DELETE m FROM dealer_materials m JOIN dealers d ON d.dealer_id = m.dealer_id "
                "JOIN users u ON u.user_id = d.user_id WHERE u.email LIKE %s", (PREFIX + "%",))
    cur.execute("DELETE d FROM dealers d JOIN users u ON u.user_id = d.user_id WHERE u.email LIKE %s",
                (PREFIX + "%",))
    cur.execute("DELETE FROM users WHERE email LIKE %s", (PREFIX + "%",))


def make_dealer(rng, i):
    d_lat = SPREAD_KM / 111.0
    d_lon = SPREAD_KM / (111.0 * math.cos(math.radians(CENTER_LAT)))
    how_many = rng.choices([1, 2, 3], weights=[50, 35, 15])[0]
    pool = dict(CATEGORIES)
    chosen = []
    for _ in range(how_many):
        cat = rng.choices(list(pool), weights=[pool[c][1] for c in pool])[0]
        chosen.append((cat, round(pool[cat][0] * rng.uniform(0.8, 1.25), 2)))
        del pool[cat]
    days = sorted(rng.sample(WEEKDAYS, rng.choice([5, 6, 6, 7, 7])), key=WEEKDAYS.index)
    return {
        "email": f"{PREFIX}{i:05d}@test.local",
        "name": f"Generated Dealer {i:05d}",
        "lat": round(rng.uniform(CENTER_LAT - d_lat, CENTER_LAT + d_lat), 6),
        "lon": round(rng.uniform(CENTER_LON - d_lon, CENTER_LON + d_lon), 6),
        "radius": round(rng.uniform(5, 30), 2),
        "capacity": round(10 ** rng.uniform(2, 3.5)),
        "days": ",".join(days),
        "verified": rng.random() < 0.6,
        "active": rng.random() < 0.95,
        "rates": chosen,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, required=True, help="how many pretend dealers to create")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT user_id FROM users WHERE role = 'ADMIN' ORDER BY user_id LIMIT 1")
    admin = cur.fetchone()
    cur.execute("SELECT COUNT(*) AS n FROM categories")
    if admin is None or cur.fetchone()["n"] < 5:
        raise SystemExit("Load schema.sql and seed_dummy_data.sql first (need an admin and 5 categories).")
    admin_id = admin["user_id"]

    started = time.time()
    try:
        delete_generated(cur)
        rng = random.Random(args.seed)
        dealers = [make_dealer(rng, i) for i in range(1, args.count + 1)]
        for start in range(0, len(dealers), BATCH):
            chunk = dealers[start:start + BATCH]
            cur.executemany(
                "INSERT INTO users (name, email, phone, password_hash, role) VALUES (%s, %s, %s, 'DUMMY_HASH', 'DEALER')",
                [(d["name"], d["email"], None) for d in chunk])
            marks = ",".join(["%s"] * len(chunk))
            cur.execute(f"SELECT user_id, email FROM users WHERE email IN ({marks})", [d["email"] for d in chunk])
            user_of = {r["email"]: r["user_id"] for r in cur.fetchall()}
            cur.executemany(
                "INSERT INTO dealers (user_id, business_name, latitude, longitude, service_radius_km, "
                "daily_capacity_kg, available_days, is_verified, verified_by, verified_at, is_active) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, IF(%s, NOW(), NULL), %s)",
                [(user_of[d["email"]], d["name"], d["lat"], d["lon"], d["radius"], d["capacity"], d["days"],
                  d["verified"], admin_id if d["verified"] else None, d["verified"], d["active"]) for d in chunk])
            marks = ",".join(["%s"] * len(chunk))
            cur.execute(f"SELECT dealer_id, user_id FROM dealers WHERE user_id IN ({marks})", list(user_of.values()))
            dealer_of = {r["user_id"]: r["dealer_id"] for r in cur.fetchall()}
            mats, rates = [], []
            for d in chunk:
                dealer_id = dealer_of[user_of[d["email"]]]
                for cat, price in d["rates"]:
                    mats.append((dealer_id, cat))
                    rates.append((dealer_id, cat, price))
            cur.executemany("INSERT INTO dealer_materials (dealer_id, category_id) VALUES (%s, %s)", mats)
            cur.executemany("INSERT INTO dealer_rates (dealer_id, category_id, price_per_kg) VALUES (%s, %s, %s)", rates)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    cur.execute("SELECT COUNT(*) AS total, SUM(is_verified) AS verified, SUM(is_active) AS active FROM dealers")
    row = cur.fetchone()
    cur.execute("SELECT COUNT(*) AS n FROM dealers d JOIN users u ON u.user_id = d.user_id WHERE u.email LIKE %s",
                (PREFIX + "%",))
    made = cur.fetchone()["n"]
    print(f"Created {made} generated dealers in {time.time() - started:.1f} s "
          f"(dealers table now has {row['total']} rows, {row['verified']} verified, {row['active']} active).")
    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
