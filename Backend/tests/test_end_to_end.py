"""
test_end_to_end.py - Engine 4 (Testing)

What this file checks: the whole PickWise flow through the real API and a real MySQL database.
It follows docs/PickWise_API_cheat_sheet.md (paths and field names) and Gate 1 (expected results).
Test 1: register -> dealer profile and rate -> photo -> listing -> ranked dealers -> request ->
        dealer counter-offer -> seller accepts -> pickup -> seller AGREE -> UPI payment with a
        reference -> the timeline lists every step (AC-09, AC-10, AC-13, AC-18, NFR-06).
Test 2: actual weight more than 10% under the estimate goes to administrator review (AC-12, AC-19).
Test 3: exactly 10% difference is not flagged (AC-12).
Test 4a and 4b: after Picked Up the seller and the dealer cannot cancel; the administrator can (FR-16).
        4b is marked as an expected failure because of defect DEF-002.
Expected numbers are worked out by hand from the rules, not copied from the program output.
These tests need a real MySQL 8.0.16 or later. Without it they are skipped, not failed.
"""

# pytest is needed for the expected-failure marker.
import pytest

# Helpers shared with the other API tests (register, make a dealer, make a listing, send requests).
from .api_helpers import make_admin, make_dealer, make_listing, ask, post, register


def make_world(client, rate=40.0, weight=100):
    """One seller, one dealer at 2 km with the given rate, one listing and one request."""
    # Register and log in a seller.
    seller = register(client, "SELLER", "seller@e2e.in")
    # Register a dealer with a profile and a metal rate, 2 km from the seller.
    dealer, dealer_id = make_dealer(client, "dealer@e2e.in", dist_km=2, rate=rate)
    # The seller creates a metal listing with one photo.
    listing_id, _ = make_listing(client, seller, weight=weight)
    # The seller sends a request to the dealer.
    request_id = ask(client, seller, listing_id, [dealer_id])[0]
    # Give everything back to the test.
    return seller, dealer, dealer_id, listing_id, request_id


def test_full_flow_with_counter_offer_upi_payment_and_timeline(client):
    """Test 1: the full flow from registration to a recorded UPI payment."""
    # Register the seller and the dealer, create the listing and send the request.
    seller, dealer, dealer_id, listing_id, rid = make_world(client, rate=40.0, weight=100)

    # Ranked dealers for the listing (Best Price profile).
    found = client.get(f"/listings/{listing_id}/dealers?profile=best_price", headers=seller).json()
    # Exactly one dealer is eligible.
    assert found["eligible_count"] == 1
    # The dealer is ranked first.
    assert found["results"][0]["dealer_id"] == dealer_id and found["results"][0]["rank"] == 1
    # The four factors are all shown (NFR-06).
    assert set(found["results"][0]["breakdown"]) == {"price", "availability", "reliability", "distance"}
    # The factor contributions add up to the total score (NFR-06).
    assert abs(sum(found["results"][0]["breakdown"].values()) - found["results"][0]["score"]) < 0.01

    # The new request starts as REQUESTED.
    assert client.get(f"/requests/{rid}", headers=seller).json()["request"]["status"] == "REQUESTED"

    # The dealer makes one counter-offer of 35 per kg (AC-09).
    countered = post(client, dealer, f"/requests/{rid}/counter", counter_rate=35)
    # The counter-offer is accepted by the server.
    assert countered.status_code == 200, countered.text
    # The seller sees it in the chat as a priced offer card.
    chat = client.get(f"/requests/{rid}/messages", headers=seller).json()["messages"]
    # One message is of kind COUNTER with 35 per kg.
    assert [m["amount_per_kg"] for m in chat if m["kind"] == "COUNTER"] == [35.0]
    # A second counter-offer is refused (only one round).
    assert post(client, dealer, f"/requests/{rid}/counter", counter_rate=30).status_code == 409

    # The seller accepts the counter-offer.
    accepted = post(client, seller, f"/requests/{rid}/accept").json()["request"]
    # The request is Accepted and the agreed rate is the counter rate (AC-09).
    assert accepted["status"] == "ACCEPTED" and accepted["agreed_rate"] == 35.0

    # The dealer records a pickup of 96 kg for an estimate of 100 kg (4%, inside the 10% limit).
    picked = post(client, dealer, f"/requests/{rid}/pickup", actual_kg=96).json()["request"]
    # The request is Picked Up and the weight is not flagged.
    assert picked["status"] == "PICKED_UP" and not picked["weight_record"]["is_mismatch"]

    # Payment is not allowed before the seller answers about the weight.
    early = post(client, dealer, f"/requests/{rid}/payment", method="UPI", reference="UPI123456")
    # It is refused with the gate WAITING_FOR_SELLER.
    assert early.status_code == 409 and early.json()["details"]["gate"] == "WAITING_FOR_SELLER"
    # The seller agrees with the weight.
    assert post(client, seller, f"/requests/{rid}/weight-response", response="AGREE").status_code == 200

    # The dealer records the payment by UPI with a reference.
    paid = post(client, dealer, f"/requests/{rid}/payment", method="UPI", reference="UPI123456").json()["request"]
    # Hand calculation: 96 kg x 35 per kg = 3,360.
    assert paid["status"] == "PAID" and paid["payment"]["amount"] == 3360.0
    # The method and the reference are stored.
    assert paid["payment"]["method"] == "UPI" and paid["payment"]["reference"] == "UPI123456"

    # Both people can read the timeline.
    for who in (seller, dealer):
        # Collect the action names in order.
        actions = [e["action"] for e in client.get(f"/requests/{rid}/timeline", headers=who).json()["events"]]
        # These steps must all be there, in this order (AC-18). Other events may sit between them.
        wanted = ["REQUEST_SENT", "COUNTER_OFFER", "REQUEST_ACCEPTED", "PICKED_UP",
                  "WEIGHT_RECORDED", "WEIGHT_AGREED", "PAYMENT_RECORDED"]
        # Walk through the timeline once and tick off the wanted steps in order.
        remaining = iter(actions)
        # Every wanted step is found after the one before it.
        assert all(step in remaining for step in wanted), actions


def test_weight_mismatch_above_10_percent_goes_to_administrator_review(client):
    """Test 2: 85 kg against 100 kg is 15% under, so the administrator must decide."""
    # Build the world and an administrator.
    seller, dealer, _, _, rid = make_world(client, rate=40.0, weight=100)
    # The administrator account is created directly in the test database.
    admin = make_admin(client)
    # The dealer accepts the request.
    post(client, dealer, f"/requests/{rid}/accept")
    # The dealer records 85 kg.
    pickup = post(client, dealer, f"/requests/{rid}/pickup", actual_kg=85)
    # The pickup is recorded.
    assert pickup.status_code == 200, pickup.text
    # The weight record is flagged and needs review.
    record = pickup.json()["request"]["weight_record"]
    # Flagged and sent for review.
    assert record["is_mismatch"] and record["needs_review"]

    # Even when the seller agrees, the payment waits for the administrator.
    post(client, seller, f"/requests/{rid}/weight-response", response="AGREE")
    # The payment is refused with the gate NEEDS_ADMIN_REVIEW.
    blocked = post(client, dealer, f"/requests/{rid}/payment", method="CASH")
    # Status 409 and the right gate.
    assert blocked.status_code == 409 and blocked.json()["details"]["gate"] == "NEEDS_ADMIN_REVIEW"

    # The administrator sees the request in the review list with the reason ABOVE_LIMIT.
    reviews = client.get("/admin/reviews", headers=admin).json()["reviews"]
    # Only this request is waiting.
    assert [r["request_id"] for r in reviews] == [rid] and reviews[0]["reason"] == "ABOVE_LIMIT"
    # The administrator approves the dealer's weight.
    assert post(client, admin, f"/admin/reviews/{rid}", decision="APPROVE_DEALER_WEIGHT").status_code == 200

    # Now the payment goes ahead. Hand calculation: 85 kg x 40 per kg = 3,400.
    paid = post(client, dealer, f"/requests/{rid}/payment", method="CASH").json()["request"]
    # Paid with the right amount.
    assert paid["status"] == "PAID" and paid["payment"]["amount"] == 3400.0


def test_exactly_10_percent_difference_is_not_flagged(client):
    """Test 3: 90 kg against 100 kg is exactly 10%, which is allowed (AC-12)."""
    # Build the world.
    seller, dealer, _, _, rid = make_world(client, rate=40.0, weight=100)
    # The dealer accepts.
    post(client, dealer, f"/requests/{rid}/accept")
    # The dealer records 90 kg.
    pickup = post(client, dealer, f"/requests/{rid}/pickup", actual_kg=90).json()
    # The weight record is not flagged and needs no review.
    record = pickup["request"]["weight_record"]
    # Not flagged.
    assert not record["is_mismatch"] and not record["needs_review"]


def pickup_ready(client):
    """A request that is already Picked Up. Returns seller, dealer, request id."""
    # Build the world.
    seller, dealer, _, _, rid = make_world(client)
    # The dealer accepts.
    post(client, dealer, f"/requests/{rid}/accept")
    # The dealer records the pickup.
    post(client, dealer, f"/requests/{rid}/pickup", actual_kg=95)
    # Give the people and the request back.
    return seller, dealer, rid


def test_after_pickup_seller_and_dealer_cannot_cancel(client):
    """Test 4a: seller and dealer are refused after Picked Up (FR-16)."""
    # A request that is Picked Up.
    seller, dealer, rid = pickup_ready(client)
    # The seller tries to cancel.
    by_seller = post(client, seller, f"/requests/{rid}/cancel", note="Changed my mind")
    # The dealer tries to cancel.
    by_dealer = post(client, dealer, f"/requests/{rid}/cancel", note="Too far")
    # Both are refused with 403 (role not allowed).
    assert by_seller.status_code == 403 and by_dealer.status_code == 403
    # The status did not change.
    assert client.get(f"/requests/{rid}", headers=seller).json()["request"]["status"] == "PICKED_UP"


def test_after_pickup_the_administrator_can_cancel(client):
    """Test 4b: the administrator can cancel after Picked Up with a note (FR-16, synopsis)."""
    # A request that is Picked Up and an administrator.
    seller, dealer, rid = pickup_ready(client)
    # The administrator account.
    admin = make_admin(client)
    # The administrator cancels with a note.
    by_admin = post(client, admin, f"/requests/{rid}/cancel", note="Admin cancel")
    # The cancel works.
    assert by_admin.status_code == 200, by_admin.text
    # The request is Cancelled and the note is saved.
    cancelled = client.get(f"/requests/{rid}", headers=seller).json()["request"]
    # Status and note.
    assert cancelled["status"] == "CANCELLED" and cancelled["cancel_note"] == "Admin cancel"
