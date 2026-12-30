"""
api_helpers.py  -  small helpers that the API tests share (register, make a dealer, ...).

THE TEST WORLD (same idea as factories.py)
    The seller is at the pin BASE_LAT / BASE_LON. A dealer is placed `dist_km`
    due north of the seller, so its distance is exactly what the test says.
"""

from datetime import date, timedelta

from app import api_queries as repo
from app.db import request_connection
from app.security import hash_password

from .factories import BASE_LAT, BASE_LON, KM_PER_DEGREE_LAT

# A 1x1 pixel PNG, the smallest valid photo.
TINY_PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
            b"\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x9a\xa0\xa0"
            b"\x00\x00\x00\x00IEND\xaeB`\x82")

PASSWORD = "password123"


def tomorrow():
    return date.today() + timedelta(days=1)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def register(client, role, email, name=None):
    """Register + log in. Returns the auth headers."""
    r = client.post("/auth/register", json={"name": name or email.split("@")[0], "email": email,
                                            "password": PASSWORD, "role": role})
    assert r.status_code == 201, r.text
    return login(client, email)


def login(client, email):
    r = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return auth(r.json()["token"])


def make_admin(client, email="admin@test.in"):
    with request_connection() as conn:
        repo.create_user(conn, "Admin", email, hash_password(PASSWORD), "ADMIN")
    return login(client, email)


def make_dealer(client, email, dist_km=2.0, rate=40.0, category="metal", radius=50, capacity=1000,
                open_days=(0, 1, 2, 3, 4, 5, 6)):
    """Register a dealer with a profile and one rate. Returns (headers, dealer_id)."""
    headers = register(client, "DEALER", email)
    r = client.post("/dealer/profile", headers=headers, json={
        "business_name": f"Dealer {email}", "latitude": BASE_LAT + dist_km / KM_PER_DEGREE_LAT,
        "longitude": BASE_LON, "service_radius_km": radius, "capacity_kg": capacity,
        "open_days": list(open_days)})
    assert r.status_code == 201, r.text
    dealer_id = r.json()["dealer"]["dealer_id"]
    r = client.put("/dealer/rates", headers=headers, json={"category": category, "rate_per_kg": rate})
    assert r.status_code == 200, r.text
    return headers, dealer_id


def upload_photo(client, headers):
    r = client.post("/uploads", headers=headers, files={"file": ("p.png", TINY_PNG, "image/png")})
    assert r.status_code == 201, r.text
    return r.json()["path"]


def make_listing(client, headers, category="metal", weight=100, search_km=10, when=None, photos=1):
    paths = [upload_photo(client, headers) for _ in range(photos)]
    for nudge in range(40):          # a repeat of the same listing is rejected; move the pin ~110 m and retry
        r = client.post("/listings", headers=headers, json={
            "category": category, "weight_kg": weight, "latitude": BASE_LAT + 0.001 * nudge,
            "longitude": BASE_LON, "search_km": search_km, "preferred_date": str(when or tomorrow()),
            "photos": paths})
        if r.status_code != 409 or r.json().get("code") != "DUPLICATE_LISTING":
            break
    assert r.status_code == 201, r.text
    return r.json()["listing"]["listing_id"], r.json()


def ask(client, headers, listing_id, dealer_ids):
    r = client.post(f"/listings/{listing_id}/requests", headers=headers, json={
        "dealer_ids": dealer_ids, "window_start": "09:00", "window_end": "11:00"})
    assert r.status_code == 201, r.text
    return r.json()["created_request_ids"]


def post(client, headers, path, **body):
    return client.post(path, headers=headers, json=body)
