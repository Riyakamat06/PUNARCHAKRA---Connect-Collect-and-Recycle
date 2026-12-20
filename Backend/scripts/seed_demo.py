"""
seed_demo.py  -  fill the database with SYNTHETIC demo accounts so the screens are not empty.

WHAT IT CREATES (all fake, for the demo only; nothing here is real data)
    * 1 administrator          admin@punarchakra.in   (only if no such account exists)
    * 12 demo dealers          dealer01@demo.in ... dealer12@demo.in
                               placed 0.5 to 22 km from the centre of Hubballi, each
                               accepting 2 to 4 categories with a rate per kg; 3 are verified
    * 1 demo seller            seller@demo.in
    All demo accounts use the password   Demo#2026

A seller who lists scrap near Hubballi therefore sees these dealers ranked, together with
any REAL dealer profile that you create yourself (a real dealer appears in the ranking when
the category, the distance, the capacity and the rate match the listing).

RUN (from the Backend folder, MySQL running, database already created with db_setup):
    python -m scripts.seed_demo
Running it again is safe: accounts that already exist are skipped.
"""
import math
import random
import sys

from sqlalchemy.exc import IntegrityError

from app import api_queries as repo
from app.db import request_connection
from app.security import hash_password

DEMO_PASSWORD = "Demo#2026"
ADMIN_EMAIL, ADMIN_PASSWORD = "admin@punarchakra.in", "ChangeMe#2026"
CENTRE_LAT, CENTRE_LON = 15.3647, 75.1240          # Hubballi
KM_PER_DEGREE = 111.195
RATE_RANGE = {"metal": (28, 42), "wood": (8, 14), "e-waste": (40, 90), "glass": (3, 7), "plastic": (10, 18)}
NAMES = ["Patil Scrap Traders", "Shree Metals", "Kittur Recyclers", "Hubli Waste Mart", "Sai Scrap Centre",
         "Basava Traders", "Gokul Recycling", "Dharwad Metal Works", "Vijaya Scrap", "Annapurna Traders",
         "Green Loop Scrap", "Kalmeshwar Dealers"]


def make_user(conn, name, email, role, password):
    existing = repo.get_user_by_email(conn, email)
    if existing:
        return existing["user_id"], False
    return repo.create_user(conn, name, email, hash_password(password), role), True


def main():
    rng = random.Random(2026)
    created = 0
    with request_connection() as conn:
        admin_id, made = make_user(conn, "Administrator", ADMIN_EMAIL, "ADMIN", ADMIN_PASSWORD)
        created += made
        make_user(conn, "Demo Seller", "seller@demo.in", "SELLER", DEMO_PASSWORD)
        categories = {c["name"]: c["category_id"] for c in repo.list_categories(conn)}
        for number in range(1, 13):
            email = f"dealer{number:02d}@demo.in"
            user_id, made = make_user(conn, f"Demo Dealer {number:02d}", email, "DEALER", DEMO_PASSWORD)
            if not made:
                continue
            created += 1
            distance, bearing = rng.uniform(0.5, 22), rng.uniform(0, 2 * math.pi)
            lat = CENTRE_LAT + distance * math.cos(bearing) / KM_PER_DEGREE
            lon = CENTRE_LON + distance * math.sin(bearing) / (KM_PER_DEGREE * math.cos(math.radians(CENTRE_LAT)))
            days = sorted(rng.sample(range(7), rng.randint(4, 7)))
            dealer_id = repo.create_dealer(conn, user_id, f"{NAMES[number - 1]} (demo)", round(lat, 6),
                                           round(lon, 6), rng.choice([15, 20, 30, 40]),
                                           rng.choice([300, 600, 1000, 2000]), days)
            verified = number in (1, 5, 9)
            if verified:
                repo.set_dealer_verified(conn, dealer_id, admin_id)
            wanted = rng.sample(["metal", "wood", "glass", "plastic"], rng.randint(1, 3))
            if verified:
                wanted.append("e-waste")
            for name in wanted:
                low, high = RATE_RANGE[name]
                repo.set_rate(conn, dealer_id, categories[name], round(rng.uniform(low, high), 2))
    print(f"Done: {created} new accounts. Demo password for every demo account: {DEMO_PASSWORD}")
    print(f"Administrator: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")


if __name__ == "__main__":
    try:
        main()
    except IntegrityError as error:
        sys.exit(f"Could not seed (is the database created? run: python -m app.db_setup)\n{error}")
