"""The profile summary numbers (seller, dealer, admin)."""
from app import api_queries as repo
from app.db import request_connection

from .api_helpers import ask, make_admin, make_dealer, make_listing, post, register


def test_summary_for_seller_dealer_and_admin(client):
    seller = register(client, "SELLER", "s@test.in")
    dealer, dealer_id = make_dealer(client, "d@test.in", dist_km=2, rate=40)
    admin = make_admin(client)
    listing_id, _ = make_listing(client, seller, weight=100)
    rid = ask(client, seller, listing_id, [dealer_id])[0]

    first = client.get("/me/summary", headers=seller).json()["summary"]
    assert first["listings_total"] == 1 and first["requests_by_status"]["REQUESTED"] == 1
    assert first["total_received"] == 0.0

    post(client, dealer, f"/requests/{rid}/accept")
    post(client, dealer, f"/requests/{rid}/pickup", actual_kg=100)
    post(client, seller, f"/requests/{rid}/weight-response", response="AGREE")
    post(client, dealer, f"/requests/{rid}/payment", method="CASH")

    s = client.get("/me/summary", headers=seller).json()["summary"]
    assert s["requests_by_status"]["PAID"] == 1 and s["total_received"] == 4000.0 and s["listings_completed"] == 1
    d = client.get("/me/summary", headers=dealer).json()["summary"]
    assert d["finished_pickups"] == 1 and d["total_paid"] == 4000.0 and d["requests_total"] == 1
    a = client.get("/me/summary", headers=admin).json()["summary"]
    assert a["users_total"] == 3 and a["dealers_total"] == 1 and a["pending_reviews"] == 0


def test_dealer_without_profile_gets_a_hint(client):
    dealer = register(client, "DEALER", "new@test.in")
    assert client.get("/me/summary", headers=dealer).json()["summary"] == {"role": "DEALER", "profile_created": False}


def test_dealer_sees_matching_open_listings_of_sellers(client):
    seller = register(client, "SELLER", "s@test.in")
    near, near_id = make_dealer(client, "near@test.in", dist_km=2, rate=40)
    wood_only, _ = make_dealer(client, "wood@test.in", dist_km=2, rate=10, category="wood")
    far, _ = make_dealer(client, "far@test.in", dist_km=40, rate=40, radius=50)   # outside seller's 10 km
    listing_id, _ = make_listing(client, seller, weight=100, search_km=10)

    got = client.get("/dealer/opportunities", headers=near).json()
    assert got["success"] and got["count"] == 1
    item = got["listings"][0]
    assert item["listing_id"] == listing_id and item["category"] == "metal"
    assert item["seller_name"] and item["distance_km"] < 3 and item["listing_weight_kg"] == 100

    assert client.get("/dealer/opportunities", headers=wood_only).json()["count"] == 0   # material not accepted
    assert client.get("/dealer/opportunities", headers=far).json()["count"] == 0         # too far

    ask(client, seller, listing_id, [near_id])                                           # already requested
    assert client.get("/dealer/opportunities", headers=near).json()["count"] == 0
    assert client.get("/dealer/opportunities", headers=seller).status_code == 403


DELHI = (28.6139, 77.2090)


def _listing_at(client, headers, lat, lon, search_km=25):
    from .api_helpers import tomorrow, upload_photo
    r = client.post("/listings", headers=headers, json={
        "category": "metal", "weight_kg": 50, "latitude": lat, "longitude": lon, "search_km": search_km,
        "preferred_date": str(tomorrow()), "photos": [upload_photo(client, headers)]})
    assert r.status_code == 201, r.text
    return r.json()["listing"]["listing_id"]


def test_demo_dealers_are_visible_to_a_new_seller_anywhere(client, monkeypatch):
    demo, demo_id = make_dealer(client, "dealer01@demo.in", dist_km=3, rate=40)   # lives near Hubballi
    with request_connection() as conn:
        repo.update_dealer(conn, demo_id, business_name="Shree Metals (demo)")
    seller = register(client, "SELLER", "brandnew@test.in")
    listing = _listing_at(client, seller, *DELHI)                                  # far away from Hubballi

    monkeypatch.setenv("DEMO_VISIBLE", "0")
    off = client.get(f"/listings/{listing}/dealers", headers=seller).json()
    assert off["eligible_count"] == 0

    monkeypatch.setenv("DEMO_VISIBLE", "1")
    on = client.get(f"/listings/{listing}/dealers", headers=seller).json()
    assert on["eligible_count"] == 1 and on["results"][0]["dealer_id"] == demo_id
    assert on["results"][0]["distance_km"] < 5                                     # same distance as in Hubballi
    assert ask(client, seller, listing, [demo_id])                                 # and a request can be sent


def test_demo_sellers_are_visible_to_a_new_dealer_anywhere(client, monkeypatch):
    seller = register(client, "SELLER", "seller01@demo.in")
    from .factories import BASE_LAT, BASE_LON
    _listing_at(client, seller, BASE_LAT, BASE_LON)                                # demo listing in Hubballi
    dealer = register(client, "DEALER", "newdealer@test.in")
    client.post("/dealer/profile", headers=dealer, json={
        "business_name": "Delhi Scrap", "latitude": DELHI[0], "longitude": DELHI[1],
        "service_radius_km": 30, "capacity_kg": 500, "open_days": [0, 1, 2, 3, 4, 5, 6]})
    client.put("/dealer/rates", headers=dealer, json={"category": "metal", "rate_per_kg": 40})

    monkeypatch.setenv("DEMO_VISIBLE", "0")
    assert client.get("/dealer/opportunities", headers=dealer).json()["count"] == 0
    monkeypatch.setenv("DEMO_VISIBLE", "1")
    got = client.get("/dealer/opportunities", headers=dealer).json()
    assert got["count"] == 1 and got["listings"][0]["distance_km"] < 1
