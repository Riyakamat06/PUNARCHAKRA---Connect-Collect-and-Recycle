"""
test_api_basics.py  -  accounts, input rules, listings and the dealer search (real database).

These tests call the API exactly like the React screens will, and check the
Gate 2 contract: the right result, or a NAMED error code in the standard format.
"""

import pytest

from .api_helpers import (PASSWORD, ask, auth, make_admin, make_dealer, make_listing, register,
                          tomorrow, upload_photo)
from .factories import BASE_LAT, BASE_LON


# ---- accounts and login ---------------------------------------------------

def test_register_login_and_me(client):
    headers = register(client, "SELLER", "asha@test.in")
    me = client.get("/me", headers=headers).json()
    assert me["user"]["email"] == "asha@test.in" and me["user"]["role"] == "SELLER"
    assert "password_hash" not in me["user"]                    # never sent out


def test_duplicate_email_wrong_password_and_missing_token(client):
    register(client, "SELLER", "asha@test.in")
    again = client.post("/auth/register", json={"name": "x", "email": "asha@test.in",
                                                "password": PASSWORD, "role": "SELLER"})
    assert again.status_code == 409 and again.json()["code"] == "CONFLICT"
    bad = client.post("/auth/login", json={"email": "asha@test.in", "password": "wrong-password"})
    assert bad.status_code == 401 and bad.json()["code"] == "AUTH_REQUIRED"
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers=auth("garbage.token")).status_code == 401


def test_validation_errors_use_the_standard_format(client):
    r = client.post("/auth/register", json={"name": "x"})        # fields missing
    body = r.json()
    assert r.status_code == 400 and body["success"] is False and body["code"] == "VALIDATION_ERROR"
    short = client.post("/auth/register", json={"name": "x", "email": "a@b.in", "password": "123", "role": "SELLER"})
    assert short.status_code == 400


def test_roles_are_enforced(client):
    seller = register(client, "SELLER", "s@test.in")
    dealer, _ = make_dealer(client, "d@test.in")
    assert client.post("/dealer/profile", headers=seller, json={}).status_code in (400, 403)
    assert client.get("/listings", headers=dealer).status_code == 403
    assert client.get("/admin/audit", headers=seller).status_code == 403


# ---- dealer profile ---------------------------------------------------------

def test_dealer_profile_rules_and_rates(client):
    headers = register(client, "DEALER", "d@test.in")
    bad = client.post("/dealer/profile", headers=headers, json={
        "business_name": "X", "latitude": 15.3, "longitude": 75.1, "service_radius_km": 0,
        "capacity_kg": 100, "open_days": [0]})
    assert bad.status_code == 400 and bad.json()["code"] == "INVALID_DEALER_DATA"
    headers, _ = make_dealer(client, "d2@test.in", rate=41.5)
    profile = client.get("/dealer/profile", headers=headers).json()["dealer"]
    assert profile["rates"] == [{"category": "metal", "rate_per_kg": 41.5}]
    assert profile["finished_pickups"] == 0 and profile["avg_rating"] is None
    assert client.put("/dealer/rates", headers=headers, json={"category": "paper", "rate_per_kg": 5}
                      ).json()["code"] == "INVALID_CATEGORY"


# ---- listings ---------------------------------------------------------------

def _listing_body(photos, **over):
    body = {"category": "metal", "weight_kg": 100, "latitude": BASE_LAT, "longitude": BASE_LON,
            "search_km": 10, "preferred_date": str(tomorrow()), "photos": photos}
    body.update(over)
    return body


def test_listing_rules_return_named_errors(client):
    seller = register(client, "SELLER", "s@test.in")
    photo = upload_photo(client, seller)
    cases = [
        (_listing_body([]), "INVALID_PHOTOS"),                                  # 0 photos
        (_listing_body([photo] * 4), "INVALID_PHOTOS"),                         # 4 photos
        (_listing_body(["/etc/passwd"]), "INVALID_PHOTOS"),                     # not our upload
        (_listing_body([photo], weight_kg=2000), "INVALID_WEIGHT"),             # over 1000 kg
        (_listing_body([photo], weight_kg=0), "INVALID_WEIGHT"),
        (_listing_body([photo], search_km=60), "INVALID_RADIUS"),               # over 50 km
        (_listing_body([photo], search_km=0.5), "INVALID_RADIUS"),
        (_listing_body([photo], category="paper"), "INVALID_CATEGORY"),
        (_listing_body([photo], preferred_date="2020-01-01"), "INVALID_PICKUP_DATE"),
        (_listing_body([photo], latitude=95), "INVALID_LOCATION"),
    ]
    for body, code in cases:
        r = client.post("/listings", headers=seller, json=body)
        assert r.status_code == 400 and r.json()["code"] == code, (code, r.text)


def test_photo_upload_rules(client):
    seller = register(client, "SELLER", "s@test.in")
    assert client.post("/uploads", headers=seller, files={"file": ("a.txt", b"hello", "text/plain")}
                       ).json()["code"] == "INVALID_PHOTOS"


def test_second_similar_listing_is_rejected_as_a_duplicate(client):
    seller = register(client, "SELLER", "s@test.in")
    _, first = make_listing(client, seller, weight=100)
    assert first["warnings"] == []
    path = upload_photo(client, seller)
    r = client.post("/listings", headers=seller, json={
        "category": "metal", "weight_kg": 102, "latitude": BASE_LAT, "longitude": BASE_LON,
        "search_km": 10, "preferred_date": str(tomorrow()), "photos": [path]})   # same 5 kg step
    assert r.status_code == 409 and r.json()["code"] == "DUPLICATE_LISTING", r.text
    assert len(client.get("/listings", headers=seller).json()["listings"]) == 1


def test_only_the_owner_can_see_a_listing(client):
    s1, s2 = register(client, "SELLER", "s1@test.in"), register(client, "SELLER", "s2@test.in")
    listing_id, _ = make_listing(client, s1)
    assert client.get(f"/listings/{listing_id}", headers=s1).status_code == 200
    assert client.get(f"/listings/{listing_id}", headers=s2).status_code == 403
    assert client.get("/listings/9999", headers=s1).status_code == 404


# ---- the search (Engine 1 + 2 + 3 together) ----------------------------------

def test_search_ranks_dealers_exactly_as_calculated_by_hand(client):
    # Same three dealers as ranking test S1: A (Rs38, 2 km) 83.19, C (Rs40, 4 km) 82.095, B (Rs42, 6 km) 81.00
    seller = register(client, "SELLER", "s@test.in")
    _, a = make_dealer(client, "a@test.in", dist_km=2, rate=38)
    _, b = make_dealer(client, "b@test.in", dist_km=6, rate=42)
    _, c = make_dealer(client, "c@test.in", dist_km=4, rate=40)
    listing_id, _ = make_listing(client, seller)

    out = client.get(f"/listings/{listing_id}/dealers", headers=seller).json()
    assert [r["dealer_id"] for r in out["results"]] == [a, c, b]
    assert [r["score"] for r in out["results"]] == pytest.approx([83.19, 82.095, 81.0], abs=0.02)
    assert out["results"][0]["rank"] == 1 and out["results"][0]["business_name"]
    assert out["eligible_count"] == 3 and out["no_dealer_found"] is False
    assert [w["code"] for w in out["warnings"]] == []

    # The second profile is read from the ranking_weights table.
    near = client.get(f"/listings/{listing_id}/dealers?profile=nearest_trusted", headers=seller).json()
    assert near["profile"] == "nearest_trusted" and near["results"][0]["dealer_id"] == a
    unknown = client.get(f"/listings/{listing_id}/dealers?profile=cheapest", headers=seller)
    assert unknown.status_code == 400 and unknown.json()["code"] == "INVALID_REQUEST"


def test_search_hard_filters_and_empty_result(client):
    seller = register(client, "SELLER", "s@test.in")
    make_dealer(client, "far@test.in", dist_km=8, rate=40, radius=5)         # beyond its OWN radius
    make_dealer(client, "small@test.in", dist_km=1, rate=40, capacity=50)    # capacity < 100 kg
    make_dealer(client, "plastic@test.in", dist_km=1, rate=40, category="plastic")   # other material
    listing_id, _ = make_listing(client, seller, weight=100, search_km=10)
    out = client.get(f"/listings/{listing_id}/dealers", headers=seller).json()
    assert out["no_dealer_found"] is True and out["results"] == []
    assert out["removed"]["distance"] == 1 and out["removed"]["capacity"] == 1


def test_ewaste_needs_a_verified_dealer(client):
    seller, admin = register(client, "SELLER", "s@test.in"), make_admin(client)
    _, dealer_id = make_dealer(client, "e@test.in", dist_km=2, rate=30, category="e-waste")
    listing_id, _ = make_listing(client, seller, category="e-waste", weight=20)
    before = client.get(f"/listings/{listing_id}/dealers", headers=seller).json()
    assert before["no_dealer_found"] and before["removed"]["verification"] == 1
    assert client.post(f"/admin/dealers/{dealer_id}/verify", headers=admin).status_code == 200
    after = client.get(f"/listings/{listing_id}/dealers", headers=seller).json()
    assert [r["dealer_id"] for r in after["results"]] == [dealer_id] and after["results"][0]["verified"] is True
    assert after["warnings"][0]["code"] == "FEW_DEALERS"                      # fewer than 3 matched


def test_only_eligible_dealers_can_be_asked(client):
    seller = register(client, "SELLER", "s@test.in")
    _, good = make_dealer(client, "g@test.in", dist_km=2)
    _, far = make_dealer(client, "f@test.in", dist_km=30, radius=100)         # outside the 10 km search
    listing_id, _ = make_listing(client, seller, search_km=10)
    r = client.post(f"/listings/{listing_id}/requests", headers=seller, json={
        "dealer_ids": [good, far], "window_start": "09:00", "window_end": "11:00"})
    assert r.status_code == 201 and len(r.json()["created_request_ids"]) == 1
    assert r.json()["skipped"] == [{"dealer_id": far, "reason": "NOT_ELIGIBLE"}]
    again = client.post(f"/listings/{listing_id}/requests", headers=seller, json={
        "dealer_ids": [good], "window_start": "09:00", "window_end": "11:00"})
    assert again.status_code == 400                                          # already requested
    bad_window = client.post(f"/listings/{listing_id}/requests", headers=seller, json={
        "dealer_ids": [good], "window_start": "11:00", "window_end": "09:00"})
    assert bad_window.status_code == 400
