"""
test_api_chat_payment.py  -  the faculty's requests of 18 Dec, end to end:
chat with a counter-offer card, payment method and reference, status timeline,
and the cancel rules (BR-15).
"""
from .api_helpers import ask, make_dealer, make_listing, post, register


def world(client, rate=40.0, weight=100):
    seller = register(client, "SELLER", "s@test.in")
    dealer, dealer_id = make_dealer(client, "d@test.in", dist_km=2, rate=rate)
    listing_id, _ = make_listing(client, seller, weight=weight)
    rid = ask(client, seller, listing_id, [dealer_id])[0]
    return seller, dealer, listing_id, rid


def paid_ready(client):
    """A request that is picked up and agreed, waiting for the payment."""
    seller, dealer, listing_id, rid = world(client)
    post(client, dealer, f"/requests/{rid}/accept")
    post(client, dealer, f"/requests/{rid}/pickup", actual_kg=95)
    post(client, seller, f"/requests/{rid}/weight-response", response="AGREE")
    return seller, dealer, rid


def test_counter_offer_opens_the_chat_and_the_seller_decides(client):
    seller, dealer, listing_id, rid = world(client, rate=40)
    post(client, dealer, f"/requests/{rid}/messages", body="Can I collect on Friday?")
    counter = post(client, dealer, f"/requests/{rid}/counter", counter_rate=36, note="Mixed metal")
    assert counter.status_code == 200 and counter.json()["request"]["counter_rate"] == 36.0

    chat = client.get(f"/requests/{rid}/messages", headers=seller).json()["messages"]
    assert [m["kind"] for m in chat] == ["TEXT", "COUNTER"]           # the offer is a chat card
    assert chat[1]["amount_per_kg"] == 36.0 and chat[1]["sender_role"] == "DEALER"
    assert chat[0]["body"] == "Can I collect on Friday?"

    post(client, seller, f"/requests/{rid}/messages", body="Okay, I accept")
    assert post(client, seller, f"/requests/{rid}/accept").json()["request"]["agreed_rate"] == 36.0


def test_only_the_two_people_of_the_request_can_chat_and_closed_requests_are_silent(client):
    seller, dealer, listing_id, rid = world(client)
    stranger = register(client, "SELLER", "other@test.in")
    assert post(client, stranger, f"/requests/{rid}/messages", body="hi").status_code == 403
    assert client.get(f"/requests/{rid}/messages", headers=stranger).status_code == 403
    assert post(client, seller, f"/requests/{rid}/messages", body="   ").status_code == 400
    post(client, dealer, f"/requests/{rid}/reject")
    assert post(client, seller, f"/requests/{rid}/messages", body="please reconsider").status_code == 400
    assert len(client.get(f"/requests/{rid}/messages", headers=seller).json()["messages"]) == 0


def test_payment_method_and_reference_are_stored(client):
    seller, dealer, rid = paid_ready(client)
    assert post(client, dealer, f"/requests/{rid}/payment", method="UPI").status_code == 400   # reference missing
    paid = post(client, dealer, f"/requests/{rid}/payment", method="UPI", reference="UPI-778899")
    payment = paid.json()["request"]["payment"]
    assert payment["method"] == "UPI" and payment["reference"] == "UPI-778899" and payment["amount"] == 3800.0
    assert paid.json()["request"]["status"] == "PAID"
    again = client.get(f"/requests/{rid}", headers=seller).json()["request"]["payment"]    # the seller sees it too
    assert again["method"] == "UPI"


def test_cash_payment_needs_no_reference(client):
    seller, dealer, rid = paid_ready(client)
    r = post(client, dealer, f"/requests/{rid}/payment", method="CASH")
    assert r.status_code == 200 and r.json()["request"]["payment"]["reference"] is None


def test_the_timeline_shows_every_step_to_both_people(client):
    seller, dealer, rid = paid_ready(client)
    post(client, dealer, f"/requests/{rid}/payment", method="CASH")
    for who in (seller, dealer):
        events = client.get(f"/requests/{rid}/timeline", headers=who).json()["events"]
        actions = [e["action"] for e in events]
        assert actions == ["REQUEST_SENT", "REQUEST_ACCEPTED", "PICKED_UP", "WEIGHT_RECORDED",
                           "WEIGHT_AGREED", "PAYMENT_RECORDED"]
        assert events[0]["actor_name"] == "s"
    stranger = register(client, "DEALER", "x@test.in")
    assert client.get(f"/requests/{rid}/timeline", headers=stranger).status_code == 403


def test_cancel_note_is_saved_and_nobody_but_admin_cancels_after_pickup(client):
    seller, dealer, listing_id, rid = world(client)
    post(client, dealer, f"/requests/{rid}/accept")
    post(client, seller, f"/requests/{rid}/cancel", note="Changed my mind")
    req = client.get(f"/requests/{rid}", headers=seller).json()["request"]
    assert req["status"] == "CANCELLED" and req["cancel_note"] == "Changed my mind"
    assert req["cancelled_from"] == "ACCEPTED"

    seller2, dealer2, rid2 = paid_ready_other(client)
    assert post(client, seller2, f"/requests/{rid2}/cancel", note="x").status_code == 403     # BR-15
    assert post(client, dealer2, f"/requests/{rid2}/cancel", note="x").status_code == 403


def paid_ready_other(client):
    seller = register(client, "SELLER", "s2@test.in")
    dealer, dealer_id = make_dealer(client, "d2@test.in", dist_km=2)
    listing_id, _ = make_listing(client, seller)
    rid = ask(client, seller, listing_id, [dealer_id])[0]
    post(client, dealer, f"/requests/{rid}/accept")
    post(client, dealer, f"/requests/{rid}/pickup", actual_kg=95)
    return seller, dealer, rid


def test_dealer_profile_can_be_saved_with_put(client):
    dealer = register(client, "DEALER", "p@test.in")
    body = {"business_name": "Patil Scrap", "latitude": 15.36, "longitude": 75.12,
            "service_radius_km": 20, "capacity_kg": 500, "open_days": [0, 1, 2]}
    assert client.put("/dealer/profile", headers=dealer, json=body).status_code == 200
    body["open_days"] = [4, 5]
    saved = client.put("/dealer/profile", headers=dealer, json=body).json()["dealer"]
    assert saved["open_days"] == [4, 5] and saved["capacity_kg"] == 500.0


def test_admin_cancels_after_pickup_with_a_note_and_the_warning_is_at_the_top(client):
    from .api_helpers import make_admin
    seller, dealer, listing_id, rid = world(client)
    admin = make_admin(client)
    post(client, dealer, f"/requests/{rid}/accept")
    picked = post(client, dealer, f"/requests/{rid}/pickup", actual_kg=80).json()       # 20% lower
    assert [w["code"] for w in picked["warnings"]] == ["WEIGHT_MISMATCH"]
    assert post(client, seller, f"/requests/{rid}/cancel", note="x").status_code == 403
    assert post(client, admin, f"/requests/{rid}/cancel").status_code == 400              # note required
    done = post(client, admin, f"/requests/{rid}/cancel", note="Seller and dealer disagree")
    assert done.status_code == 200 and done.json()["request"]["status"] == "CANCELLED"
    assert client.get(f"/listings/{listing_id}", headers=seller).json()["listing"]["status"] == "OPEN"


def test_pickup_inside_the_limit_has_an_empty_warning_list(client):
    seller, dealer, listing_id, rid = world(client)
    post(client, dealer, f"/requests/{rid}/accept")
    assert post(client, dealer, f"/requests/{rid}/pickup", actual_kg=98).json()["warnings"] == []


def test_a_photo_up_to_5_mb_is_accepted_and_larger_is_refused(client):
    from .api_helpers import TINY_PNG
    seller = register(client, "SELLER", "p@test.in")
    big = TINY_PNG + b"\x00" * (4 * 1024 * 1024)          # about 4 MB
    ok = client.post("/uploads", headers=seller, files={"file": ("a.png", big, "image/png")})
    assert ok.status_code == 201
    too_big = client.post("/uploads", headers=seller,
                          files={"file": ("b.png", TINY_PNG + b"\x00" * (5 * 1024 * 1024), "image/png")})
    assert too_big.status_code == 400
