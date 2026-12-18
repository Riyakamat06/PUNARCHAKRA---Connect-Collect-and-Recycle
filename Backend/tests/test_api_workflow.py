"""
test_api_workflow.py  -  the whole request workflow, end to end, on a real database.

This is the Gate 4 A3 evidence: "integrated end-to-end workflow validated across
all three engines" (Engine 1 = database, Engine 2 = rules, Engine 3 = API).
"""

import pytest

from .api_helpers import ask, make_admin, make_dealer, make_listing, post, register


def world(client, rate=40.0, weight=100):
    """One seller, one dealer, one listing, one request. Returns everything a test needs."""
    seller = register(client, "SELLER", "s@test.in")
    dealer, dealer_id = make_dealer(client, "d@test.in", dist_km=2, rate=rate)
    listing_id, _ = make_listing(client, seller, weight=weight)
    request_id = ask(client, seller, listing_id, [dealer_id])[0]
    return seller, dealer, dealer_id, listing_id, request_id


def status(client, headers, request_id):
    return client.get(f"/requests/{request_id}", headers=headers).json()["request"]["status"]


# ---- the happy path ------------------------------------------------------------

def test_full_happy_path_from_listing_to_rating(client):
    seller, dealer, dealer_id, listing_id, rid = world(client, rate=40.0, weight=100)
    assert status(client, seller, rid) == "REQUESTED"

    assert post(client, dealer, f"/requests/{rid}/accept").json()["request"]["status"] == "ACCEPTED"
    assert client.get(f"/listings/{listing_id}", headers=seller).json()["listing"]["status"] == "ASSIGNED"

    # Pickup: 95 kg against an estimate of 100 kg = 5%, inside the 10% limit.
    picked = post(client, dealer, f"/requests/{rid}/pickup", actual_kg=95).json()["request"]
    assert picked["status"] == "PICKED_UP" and picked["weight_record"]["is_mismatch"] == 0
    assert picked["mismatch_review"] is None

    # The payment must wait for the seller's Agree.
    early = post(client, dealer, f"/requests/{rid}/payment")
    assert early.status_code == 409 and early.json()["details"]["gate"] == "WAITING_FOR_SELLER"

    assert post(client, seller, f"/requests/{rid}/weight-response", response="AGREE").status_code == 200
    paid = post(client, dealer, f"/requests/{rid}/payment").json()["request"]
    assert paid["status"] == "PAID" and paid["payment"]["amount"] == 3800.0      # 95 kg x Rs40, exact

    assert client.get(f"/listings/{listing_id}", headers=seller).json()["listing"]["status"] == "CLOSED"
    rated = post(client, seller, f"/requests/{rid}/rating", stars=5, review="On time")
    assert rated.status_code == 201
    assert post(client, seller, f"/requests/{rid}/rating", stars=4).status_code == 409   # only once

    profile = client.get("/dealer/profile", headers=dealer).json()["dealer"]
    assert profile["finished_pickups"] == 1 and profile["avg_rating"] == 5.0


# ---- negotiation ---------------------------------------------------------------

def test_counter_offer_is_one_round_and_the_agreed_rate_is_the_counter(client):
    seller, dealer, _, _, rid = world(client, rate=40.0)
    assert post(client, dealer, f"/requests/{rid}/counter", counter_rate=36).json()["request"]["status"] == "COUNTER_OFFER"
    assert post(client, dealer, f"/requests/{rid}/counter", counter_rate=30).status_code == 409   # no 2nd round
    assert post(client, dealer, f"/requests/{rid}/accept").status_code == 403    # dealer cannot accept own counter
    accepted = post(client, seller, f"/requests/{rid}/accept").json()["request"]
    assert accepted["status"] == "ACCEPTED" and accepted["agreed_rate"] == 36.0


def test_reject_and_withdraw(client):
    seller, dealer, dealer_id, listing_id, rid = world(client)
    assert post(client, dealer, f"/requests/{rid}/reject").json()["request"]["status"] == "REJECTED"
    assert post(client, dealer, f"/requests/{rid}/accept").status_code == 409     # final status

    dealer2, d2 = make_dealer(client, "d2@test.in", dist_km=3)
    rid2 = ask(client, seller, listing_id, [d2])[0]
    assert post(client, seller, f"/requests/{rid2}/withdraw").json()["request"]["status"] == "CANCELLED"


def test_pending_requests_never_expire_and_only_one_dealer_wins_a_listing(client):
    seller = register(client, "SELLER", "s@test.in")
    d1, id1 = make_dealer(client, "d1@test.in", dist_km=2)
    d2, id2 = make_dealer(client, "d2@test.in", dist_km=3)
    listing_id, _ = make_listing(client, seller)
    r1, r2 = ask(client, seller, listing_id, [id1, id2])
    assert post(client, d1, f"/requests/{r1}/accept").status_code == 200
    second = post(client, d2, f"/requests/{r2}/accept")
    assert second.status_code == 409 and second.json()["code"] == "CONFLICT"
    assert status(client, d2, r2) == "REQUESTED"                  # still waiting, not expired


def test_seller_or_dealer_can_cancel_before_pickup_and_listing_reopens(client):
    seller, dealer, _, listing_id, rid = world(client)
    post(client, dealer, f"/requests/{rid}/accept")
    assert post(client, seller, f"/requests/{rid}/cancel", note="Changed my mind").status_code == 200
    assert client.get(f"/listings/{listing_id}", headers=seller).json()["listing"]["status"] == "OPEN"
    stats = client.get("/dealer/profile", headers=dealer).json()["dealer"]
    assert stats["finished_pickups"] == 0


# ---- weight mismatch and the administrator -----------------------------------------

def test_weight_mismatch_goes_to_admin_who_approves_then_payment_works(client):
    seller, dealer, _, _, rid = world(client, rate=40.0, weight=100)
    admin = make_admin(client)
    post(client, dealer, f"/requests/{rid}/accept")
    picked = post(client, dealer, f"/requests/{rid}/pickup", actual_kg=80).json()["request"]   # 20% lower
    assert picked["weight_record"]["is_mismatch"] == 1 and picked["mismatch_review"]["reason"] == "ABOVE_LIMIT"
    assert post(client, seller, f"/requests/{rid}/weight-response", response="AGREE").status_code == 200

    blocked = post(client, dealer, f"/requests/{rid}/payment")        # seller agreed, but above 10%
    assert blocked.status_code == 409 and blocked.json()["details"]["gate"] == "NEEDS_ADMIN_REVIEW"

    pending = client.get("/admin/reviews", headers=admin).json()["reviews"]
    assert [r["request_id"] for r in pending] == [rid]
    decision = post(client, admin, f"/admin/reviews/{rid}", decision="APPROVE_DEALER_WEIGHT")
    assert decision.json()["review"]["decision"] == "APPROVE_DEALER_WEIGHT"
    assert post(client, admin, f"/admin/reviews/{rid}", decision="APPROVE_DEALER_WEIGHT").status_code == 409

    paid = post(client, dealer, f"/requests/{rid}/payment").json()["request"]
    assert paid["status"] == "PAID" and paid["payment"]["amount"] == 3200.0     # 80 kg x Rs40


def test_seller_disagrees_and_admin_cancels_with_a_note(client):
    seller, dealer, _, listing_id, rid = world(client)
    admin = make_admin(client)
    post(client, dealer, f"/requests/{rid}/accept")
    post(client, dealer, f"/requests/{rid}/pickup", actual_kg=98)               # only 2% off
    post(client, seller, f"/requests/{rid}/weight-response", response="DISAGREE")
    assert client.get("/admin/reviews", headers=admin).json()["reviews"][0]["reason"] == "SELLER_DISAGREED"

    # After Picked Up neither the seller nor the dealer can cancel (BR-15).
    assert post(client, seller, f"/requests/{rid}/cancel").status_code == 403
    assert post(client, dealer, f"/requests/{rid}/cancel").status_code == 403
    assert post(client, dealer, f"/requests/{rid}/payment").json()["details"]["gate"] == "NEEDS_ADMIN_REVIEW"

    no_note = post(client, admin, f"/admin/reviews/{rid}", decision="CANCEL_PICKUP")
    assert no_note.status_code == 400
    done = post(client, admin, f"/admin/reviews/{rid}", decision="CANCEL_PICKUP", note="Weights disputed")
    assert done.json()["request_status"] == "CANCELLED"
    assert client.get(f"/listings/{listing_id}", headers=seller).json()["listing"]["status"] == "OPEN"


# ---- who may do what -----------------------------------------------------------

def test_people_outside_a_request_cannot_touch_it(client):
    seller, dealer, _, _, rid = world(client)
    other_dealer, _ = make_dealer(client, "other@test.in", dist_km=4)
    other_seller = register(client, "SELLER", "s2@test.in")
    for headers in (other_dealer, other_seller):
        assert client.get(f"/requests/{rid}", headers=headers).status_code == 403
        assert post(client, headers, f"/requests/{rid}/accept").status_code == 403
    assert post(client, seller, f"/requests/{rid}/accept").status_code == 403   # seller cannot accept a plain request
    assert post(client, dealer, f"/requests/{rid}/pickup", actual_kg=90).status_code == 409   # not accepted yet
    assert post(client, dealer, f"/requests/{rid}/payment").status_code == 409


def test_rating_only_after_payment_and_stars_1_to_5(client):
    seller, dealer, _, _, rid = world(client)
    assert post(client, seller, f"/requests/{rid}/rating", stars=5).status_code == 409
    assert post(client, seller, f"/requests/{rid}/rating", stars=9).status_code == 400


# ---- the administrator's settings ---------------------------------------------------

def test_admin_changes_weights_and_they_are_used_by_the_search(client):
    seller = register(client, "SELLER", "s@test.in")
    admin = make_admin(client)
    # X: high rate, far.  Y: low rate, very near.  best_price picks X; all-distance picks Y.
    _, x = make_dealer(client, "x@test.in", dist_km=8, rate=50)
    _, y = make_dealer(client, "y@test.in", dist_km=1, rate=30)
    listing_id, _ = make_listing(client, seller)
    first = client.get(f"/listings/{listing_id}/dealers", headers=seller).json()
    assert first["results"][0]["dealer_id"] == x

    bad = client.put("/admin/weights/best_price", headers=admin,
                     json={"price": 50, "availability": 10, "reliability": 10, "distance": 10})
    assert bad.status_code == 400 and bad.json()["code"] == "WEIGHTS_INVALID"
    ok = client.put("/admin/weights/best_price", headers=admin,
                    json={"price": 0, "availability": 0, "reliability": 0, "distance": 100})
    assert ok.json()["weights"]["distance"] == 100
    second = client.get(f"/listings/{listing_id}/dealers", headers=seller).json()
    assert second["results"][0]["dealer_id"] == y


def test_admin_can_switch_a_category_off_and_everything_is_audited(client):
    seller, admin = register(client, "SELLER", "s@test.in"), make_admin(client)
    glass = [c for c in client.get("/admin/categories", headers=admin).json()["categories"]
             if c["name"] == "glass"][0]["category_id"]
    client.patch(f"/admin/categories/{glass}", headers=admin, json={"is_active": False})
    assert "glass" not in [c["name"] for c in client.get("/categories").json()["categories"]]
    make_listing(client, seller)                                     # makes some audit lines
    actions = {row["action"] for row in client.get("/admin/audit", headers=admin).json()["log"]}
    assert {"REGISTER", "CREATE_LISTING", "SET_CATEGORY_ACTIVE"} <= actions
