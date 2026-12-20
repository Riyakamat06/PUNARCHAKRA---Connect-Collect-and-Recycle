"""Tests for the repository layer. They run against a REAL MySQL 8.0.16+ database
that has been loaded with schema.sql, triggers.sql, indexes.sql, seed_dummy_data.sql
and procedures.sql (in that order). They are skipped if no database is reachable.

Set DB_HOST, DB_PORT, DB_USER, DB_PASSWORD (and DB_NAME) before running:
    pytest backend/app/repository/tests -v

Seed data used: seller users 2,3,4; admin user 1; dealer 1 = user 5 (Metal 34.00),
dealer 2 = user 6 (Metal 32.00), dealer 3 = user 7 (Metal 36.00).
Each test creates its own listings, so tests can be re-run without reloading.
"""
import threading
import uuid
from datetime import date, time, timedelta
from decimal import Decimal

import pytest

from app.repository import (
    DatabaseRuleError, NotAllowedError, NotFoundError, accept_request, add_rating, admin_review_weight,
    cancel_request, create_listing, create_request, dealer_counter, dealer_reject,
    fetch_candidates, get_ranking_weights, mark_picked_up, record_payment, record_weight,
    seller_confirm_weight, seller_reject_counter,
    add_message, get_timeline, list_messages,
    create_dealer_profile, create_user, get_user, get_user_by_email, verify_dealer,
)
from app.repository.connection import get_connection, transaction

try:
    get_connection().close()
except Exception:  # no database -> skip everything in this file
    pytest.skip("MySQL database not reachable", allow_module_level=True)

SELLER, SELLER2, ADMIN = 2, 3, 1
D1_USER, D2_USER, D3_USER = 5, 6, 7        # users of dealer 1, 2, 3
WHEN = dict(preferred_date=date.today() + timedelta(days=2), window_start=time(10, 0), window_end=time(12, 0))
METAL, EWASTE = 1, 3


def new_listing(weight=40, category=METAL, seller=SELLER):
    return create_listing(seller, category, weight, 15.3640, 75.1235, ["a.jpg"])


def row(sql, *params):
    with transaction() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def status_of(request_id):
    return row("SELECT status FROM requests WHERE request_id=%s", request_id)["status"]


def listing_status(listing_id):
    return row("SELECT status FROM listings WHERE listing_id=%s", listing_id)["status"]


def paid_amount(payment_id):
    return row("SELECT amount FROM payments WHERE payment_id=%s", payment_id)["amount"]


def picked_up_request(weight=40, dealer_id=1, dealer_user=D1_USER):
    """Helper: listing + request accepted by the dealer + picked up. Returns (listing_id, request_id)."""
    lid = new_listing(weight)
    rid = create_request(SELLER, lid, dealer_id, **WHEN)
    accept_request(rid, dealer_user)
    mark_picked_up(rid, dealer_user)
    return lid, rid


# ------------------------------------------------------------ listings
def test_listing_needs_1_to_3_photos():
    with pytest.raises(DatabaseRuleError):
        create_listing(SELLER, METAL, 10, 15.3, 75.1, [])
    with pytest.raises(DatabaseRuleError):
        create_listing(SELLER, METAL, 10, 15.3, 75.1, ["1", "2", "3", "4"])
    lid = create_listing(SELLER, METAL, 10, 15.3, 75.1, ["1", "2", "3"])
    assert row("SELECT COUNT(*) AS n FROM listing_photos WHERE listing_id=%s", lid)["n"] == 3


def test_listing_weight_limits_and_rollback():
    with pytest.raises(DatabaseRuleError):
        create_listing(SELLER, METAL, 0, 15.3, 75.1, ["a.jpg"])
    with pytest.raises(DatabaseRuleError):
        create_listing(SELLER, METAL, 5001, 15.3, 75.1, ["a.jpg"])
    with pytest.raises(DatabaseRuleError):      # a dealer user cannot own a listing
        create_listing(D1_USER, METAL, 10, 15.3, 75.1, ["a.jpg"])


# ------------------------------------------------------- search helpers
def test_fetch_candidates_returns_expected_fields():
    found = fetch_candidates(METAL, 15.3647, 75.1240, 20)
    ids = {d["dealer_id"] for d in found}
    assert {1, 2, 3} <= ids
    assert 5 not in ids        # dealer 5 only takes e-waste
    assert 10 not in ids       # dealer 10 is inactive
    d1 = next(d for d in found if d["dealer_id"] == 1)
    assert d1["price_per_kg"] == 34.0 and d1["is_verified"] is True
    assert d1["distance_km"] < 1.0
    assert d1["available_days"][:2] == ["MON", "TUE"]
    assert isinstance(d1["completed_pickups"], int)


def test_fetch_candidates_bounding_box_excludes_far_dealers():
    near = {d["dealer_id"] for d in fetch_candidates(METAL, 15.3647, 75.1240, 1)}
    wide = {d["dealer_id"] for d in fetch_candidates(METAL, 15.3647, 75.1240, 30)}
    assert near < wide and 1 in near


def test_ranking_weights_for_both_profiles():
    best = get_ranking_weights("BEST_PRICE")
    near = get_ranking_weights("NEAREST_TRUSTED")
    assert best == {"price": 0.4, "availability": 0.25, "reliability": 0.2, "distance": 0.15}
    assert near["distance"] == 0.35 and round(sum(near.values()), 6) == 1.0
    with pytest.raises(DatabaseRuleError):
        get_ranking_weights("CHEAPEST")


# ------------------------------------------------------- request rules
def test_request_hard_rules():
    lid = new_listing()
    with pytest.raises(DatabaseRuleError):              # dealer 5 does not take metal
        create_request(SELLER, lid, 5, **WHEN)
    with pytest.raises(NotAllowedError):                # not this listing's seller
        create_request(SELLER2, lid, 1, **WHEN)
    with pytest.raises(DatabaseRuleError):              # window ends before it starts
        create_request(SELLER, lid, 1, preferred_date=WHEN["preferred_date"],
                       window_start=time(12, 0), window_end=time(10, 0))
    rid = create_request(SELLER, lid, 1, ranking_profile="BEST_PRICE", rank_position=1,
                         score_snapshot=0.7123, **WHEN)
    assert row("SELECT price_at_request AS p FROM requests WHERE request_id=%s", rid)["p"] == Decimal("34.00")
    with pytest.raises(DatabaseRuleError):              # same dealer twice
        create_request(SELLER, lid, 1, **WHEN)


def test_ewaste_needs_verified_dealer():
    with get_connection() as conn:                      # give unverified dealer 4 an e-waste rate (idempotent)
        cur = conn.cursor()
        cur.execute("INSERT IGNORE INTO dealer_materials (dealer_id, category_id) VALUES (4, 3)")
        cur.execute("INSERT IGNORE INTO dealer_rates (dealer_id, category_id, price_per_kg) VALUES (4, 3, 50)")
        conn.commit()
    lid = new_listing(10, category=EWASTE)
    with pytest.raises(DatabaseRuleError, match="verified"):
        create_request(SELLER, lid, 4, **WHEN)
    assert create_request(SELLER, lid, 1, **WHEN)       # verified dealer 1 is fine


def test_listing_without_photo_cannot_get_a_request():
    with transaction() as cur:
        cur.execute("INSERT INTO listings (seller_id, category_id, est_weight_kg, latitude, longitude) "
                    "VALUES (%s, %s, 10, 15.3, 75.1)", (SELLER, METAL))
        lid = cur.lastrowid
    with pytest.raises(DatabaseRuleError, match="photo"):
        create_request(SELLER, lid, 1, **WHEN)


# --------------------------------------------- accept, counter, cancel
def test_dealer_accept_uses_request_price_and_cancels_others():
    lid = new_listing()
    r1 = create_request(SELLER, lid, 1, **WHEN)
    r2 = create_request(SELLER, lid, 2, **WHEN)
    assert accept_request(r1, D1_USER) == Decimal("34.00")
    assert status_of(r1) == "ACCEPTED" and status_of(r2) == "CANCELLED"
    assert listing_status(lid) == "ACCEPTED"


def test_wrong_person_cannot_accept():
    lid = new_listing()
    r1 = create_request(SELLER, lid, 1, **WHEN)
    with pytest.raises(DatabaseRuleError, match="requested dealer"):
        accept_request(r1, D2_USER)
    with pytest.raises(DatabaseRuleError, match="requested dealer"):
        accept_request(r1, SELLER)
    with pytest.raises(NotAllowedError):
        dealer_reject(r1, D2_USER)
    assert status_of(r1) == "REQUESTED"


def test_one_counter_offer_and_seller_accepts_counter_price():
    lid = new_listing()
    rid = create_request(SELLER, lid, 3, **WHEN)
    dealer_counter(rid, D3_USER, 37)
    with pytest.raises(DatabaseRuleError, match="one counter"):
        dealer_counter(rid, D3_USER, 40)
    with pytest.raises(DatabaseRuleError, match="only the seller"):
        accept_request(rid, D3_USER)                    # the dealer cannot accept their own counter
    assert accept_request(rid, SELLER) == Decimal("37.00")


def test_seller_rejects_counter():
    rid = create_request(SELLER, new_listing(), 3, **WHEN)
    dealer_counter(rid, D3_USER, 37)
    seller_reject_counter(rid, SELLER)
    assert status_of(rid) == "REJECTED"


def test_cancel_accepted_reopens_listing():
    lid = new_listing()
    rid = create_request(SELLER, lid, 1, **WHEN)
    accept_request(rid, D1_USER)
    with pytest.raises(NotAllowedError):
        cancel_request(rid, D2_USER)
    cancel_request(rid, SELLER)
    assert status_of(rid) == "CANCELLED" and listing_status(lid) == "OPEN"
    assert accept_request(create_request(SELLER, lid, 2, **WHEN), D2_USER) == Decimal("32.00")


# ------------------------------------------- weight, review, payment
def test_full_flow_with_mismatch_to_payment_and_rating():
    lid, rid = picked_up_request(weight=40)
    w = record_weight(rid, D1_USER, 52)                 # 30% over
    assert w == {"difference_pct": 30.0, "needs_review": True}
    with pytest.raises(DatabaseRuleError, match="seller has not confirmed"):
        record_payment(rid, D1_USER)
    seller_confirm_weight(rid, SELLER, True)
    with pytest.raises(DatabaseRuleError, match="not approved"):
        record_payment(rid, D1_USER)                    # >10% still needs the admin
    with pytest.raises(DatabaseRuleError, match="ADMIN"):
        admin_review_weight(rid, SELLER, "APPROVED", "I approve")
    with pytest.raises(DatabaseRuleError):
        admin_review_weight(rid, ADMIN, "APPROVED", "   ")   # blank note
    admin_review_weight(rid, ADMIN, "APPROVED", "Scale photo checked")
    assert paid_amount(record_payment(rid, D1_USER)) == Decimal("1768.00")      # 52 x 34.00
    assert status_of(rid) == "PAID" and listing_status(lid) == "COMPLETED"
    with pytest.raises(NotAllowedError):
        add_rating(rid, SELLER2, 5)
    add_rating(rid, SELLER, 5, "Good dealer")
    with pytest.raises(DatabaseRuleError):
        add_rating(rid, SELLER, 4)                      # only one rating per request
    assert row("SELECT COUNT(*) n FROM audit_log WHERE entity_type='REQUEST' AND entity_id=%s", rid)["n"] >= 8


def test_exactly_10_percent_is_not_flagged_and_pays_without_admin():
    _, rid = picked_up_request(weight=40)
    assert record_weight(rid, D1_USER, 44) == {"difference_pct": 10.0, "needs_review": False}
    seller_confirm_weight(rid, SELLER, True)
    assert paid_amount(record_payment(rid, D1_USER)) == Decimal("1496.00")      # 44 x 34.00


def test_seller_disagree_forces_review_and_admin_can_cancel():
    lid, rid = picked_up_request(weight=40)
    assert record_weight(rid, D1_USER, 41)["needs_review"] is False
    assert seller_confirm_weight(rid, SELLER, False) == {"needs_review": True}
    admin_review_weight(rid, ADMIN, "CANCELLED", "Weight not believable")
    assert status_of(rid) == "CANCELLED" and listing_status(lid) == "OPEN"


def test_payment_and_weight_order_rules():
    lid = new_listing()
    rid = create_request(SELLER, lid, 1, **WHEN)
    accept_request(rid, D1_USER)
    with pytest.raises(DatabaseRuleError):              # not picked up yet
        record_weight(rid, D1_USER, 40)
    with pytest.raises(DatabaseRuleError):
        record_payment(rid, D1_USER)
    with pytest.raises(DatabaseRuleError, match="Illegal"):   # jump ACCEPTED -> PAID
        with transaction() as cur:
            cur.execute("UPDATE requests SET status='PAID' WHERE request_id=%s", (rid,))


# ------------------------------------------------------ concurrency
@pytest.mark.parametrize("round_no", range(5))
def test_two_dealers_accepting_at_once_only_one_wins(round_no):
    lid = new_listing()
    r1 = create_request(SELLER, lid, 1, **WHEN)
    r2 = create_request(SELLER, lid, 2, **WHEN)
    barrier = threading.Barrier(2)
    outcome = {}

    def attempt(name, rid, user):
        barrier.wait()
        try:
            accept_request(rid, user)
            outcome[name] = "OK"
        except DatabaseRuleError as err:
            outcome[name] = err.message

    t1 = threading.Thread(target=attempt, args=("d1", r1, D1_USER))
    t2 = threading.Thread(target=attempt, args=("d2", r2, D2_USER))
    t1.start(); t2.start(); t1.join(); t2.join()

    winners = [k for k, v in outcome.items() if v == "OK"]
    assert len(winners) == 1, outcome
    loser = "d2" if winners == ["d1"] else "d1"
    assert "already has an accepted dealer" in outcome[loser]
    assert row("SELECT COUNT(*) n FROM requests WHERE listing_id=%s AND status='ACCEPTED'", lid)["n"] == 1


# ------------------------------------------------ 20 Dec additions
def weighed_request(actual=40):
    """Picked up, weight recorded (within 10%), seller agreed: ready to pay. Returns request_id."""
    _, rid = picked_up_request(weight=40)
    record_weight(rid, D1_USER, actual)
    seller_confirm_weight(rid, SELLER, True)
    return rid


def test_listing_weight_limit_is_1_to_1000():
    for bad in (0, 0.5, 1001):
        with pytest.raises(DatabaseRuleError):
            create_listing(SELLER, METAL, bad, 15.3, 75.1, ["a.jpg"])
    assert create_listing(SELLER, METAL, 1000, 15.3, 75.1, ["a.jpg"])
    assert create_listing(SELLER, METAL, 1, 15.3, 75.1, ["a.jpg"])


def test_message_by_outsider_blocked_and_party_can_chat():
    rid = create_request(SELLER, new_listing(), 1, **WHEN)
    with pytest.raises(DatabaseRuleError, match="only the seller or the dealer"):
        add_message(rid, SELLER2, "hello")              # another seller
    with pytest.raises(DatabaseRuleError, match="only the seller or the dealer"):
        add_message(rid, D2_USER, "hello")              # another dealer
    with pytest.raises(DatabaseRuleError):
        add_message(rid, SELLER, "   ")                 # blank text
    add_message(rid, SELLER, "Can you come in the morning?")
    add_message(rid, D1_USER, "Yes, 10 am")
    msgs = list_messages(rid, SELLER)
    assert [m["sender_role"] for m in msgs] == ["SELLER", "DEALER"]
    assert [m["kind"] for m in msgs] == ["TEXT", "TEXT"] and msgs[1]["sender_name"] == "Dealer Kumar"
    assert len(list_messages(rid, ADMIN)) == 2
    with pytest.raises(NotAllowedError):
        list_messages(rid, SELLER2)                     # outsider cannot read


def test_message_after_rejected_or_cancelled_blocked():
    rid = create_request(SELLER, new_listing(), 1, **WHEN)
    dealer_reject(rid, D1_USER)
    with pytest.raises(DatabaseRuleError, match="closed"):
        add_message(rid, SELLER, "please reconsider")
    rid2 = create_request(SELLER, new_listing(), 2, **WHEN)
    cancel_request(rid2, SELLER)
    with pytest.raises(DatabaseRuleError, match="closed"):
        add_message(rid2, D2_USER, "ok")


def test_counter_creates_a_counter_message():
    rid = create_request(SELLER, new_listing(), 3, **WHEN)
    dealer_counter(rid, D3_USER, 37, note="Metal is mixed")
    m = list_messages(rid, SELLER)[-1]
    assert (m["kind"], m["amount_per_kg"], m["body"], m["sender_id"]) == ("COUNTER", Decimal("37.00"), "Metal is mixed", D3_USER)
    assert status_of(rid) == "COUNTER_OFFER"
    with pytest.raises(DatabaseRuleError, match="one counter"):
        dealer_counter(rid, D3_USER, 40)
    assert len(list_messages(rid, SELLER)) == 1         # the refused counter left no message behind
    with pytest.raises(DatabaseRuleError):
        dealer_counter(create_request(SELLER, new_listing(), 3, **WHEN), D3_USER, 0)   # price must be > 0


def test_payment_method_and_reference_rules():
    rid = weighed_request()
    with pytest.raises(DatabaseRuleError):
        record_payment(rid, D1_USER, method="UPI")                      # reference missing
    with pytest.raises(DatabaseRuleError):
        record_payment(rid, D1_USER, method="UPI", reference="  ")      # blank reference
    with pytest.raises(DatabaseRuleError):
        record_payment(rid, D1_USER, method="CHEQUE", reference="123")  # not allowed method
    pid = record_payment(rid, D1_USER, method="UPI", reference="UPI-REF-001")
    p = row("SELECT method, reference FROM payments WHERE payment_id=%s", pid)
    assert (p["method"], p["reference"]) == ("UPI", "UPI-REF-001")
    rid2 = weighed_request()
    assert paid_amount(record_payment(rid2, D1_USER)) == Decimal("1360.00")   # CASH, no reference needed, 40 x 34
    assert row("SELECT reference FROM payments WHERE request_id=%s", rid2)["reference"] is None
    rid3 = weighed_request()
    record_payment(rid3, D1_USER, method="BANK_TRANSFER", reference="NEFT-778")


def test_cancel_after_picked_up_only_admin_and_note_saved():
    lid, rid = picked_up_request()
    with pytest.raises(NotAllowedError, match="only an admin"):
        cancel_request(rid, SELLER, note="changed my mind")
    with pytest.raises(NotAllowedError, match="only an admin"):
        cancel_request(rid, D1_USER)
    assert status_of(rid) == "PICKED_UP"
    cancel_request(rid, ADMIN, note="Dealer did not weigh")
    r = row("SELECT status, cancel_note, cancelled_from FROM requests WHERE request_id=%s", rid)
    assert (r["status"], r["cancel_note"], r["cancelled_from"]) == ("CANCELLED", "Dealer did not weigh", "PICKED_UP")
    assert listing_status(lid) == "OPEN"
    # before pickup the seller may still cancel, and the note is saved
    rid2 = create_request(SELLER, new_listing(), 2, **WHEN)
    cancel_request(rid2, SELLER, note="sold elsewhere")
    r2 = row("SELECT cancel_note, cancelled_from FROM requests WHERE request_id=%s", rid2)
    assert (r2["cancel_note"], r2["cancelled_from"]) == ("sold elsewhere", "REQUESTED")


def test_timeline_in_order_and_permissions():
    lid = new_listing()
    rid = create_request(SELLER, lid, 1, **WHEN)
    accept_request(rid, D1_USER)
    add_message(rid, SELLER, "see you")
    mark_picked_up(rid, D1_USER)
    t = get_timeline(rid, SELLER)
    assert [e["action"] for e in t] == ["REQUEST_SENT", "REQUEST_ACCEPTED", "MESSAGE_SENT", "PICKED_UP"]
    assert [e["actor_id"] for e in t] == [SELLER, D1_USER, SELLER, D1_USER]
    assert t[0]["actor_name"] == "Seller Asha" and t == sorted(t, key=lambda e: e["log_id"])
    assert len(get_timeline(rid, ADMIN)) == 4 and len(get_timeline(rid, D1_USER)) == 4
    with pytest.raises(NotAllowedError):
        get_timeline(rid, SELLER2)


# ------------------------------------------------ real users
def fresh_email():
    return f"{uuid.uuid4().hex[:10]}@pytest.local"


def test_register_and_lookup_user():
    email = fresh_email()
    uid = create_user("  Real Seller ", email.upper(), "9999999999", "HASH123", "SELLER")
    u = get_user_by_email(" " + email + " ")                 # login lookup ignores case and spaces
    assert (u["user_id"], u["name"], u["role"], u["password_hash"]) == (uid, "Real Seller", "SELLER", "HASH123")
    assert u["email"] == email and bool(u["is_active"]) is True
    assert "password_hash" not in get_user(uid)              # safe profile has no hash
    assert get_user_by_email("nobody@pytest.local") is None
    assert row("SELECT COUNT(*) n FROM audit_log WHERE action='USER_REGISTERED' AND entity_id=%s", uid)["n"] == 1
    with pytest.raises(NotFoundError):
        get_user(99999999)


def test_duplicate_email_and_admin_registration_refused():
    email = fresh_email()
    create_user("A", email, None, "H", "DEALER")
    with pytest.raises(DatabaseRuleError, match="already registered"):
        create_user("B", email.upper(), None, "H", "SELLER")
    with pytest.raises(DatabaseRuleError, match="SELLER or DEALER"):
        create_user("Evil", fresh_email(), None, "H", "ADMIN")
    for bad in ({"password_hash": ""}, {"name": ""}):
        args = dict(name="N", email=fresh_email(), phone=None, password_hash="H", role="SELLER") | bad
        with pytest.raises(DatabaseRuleError):
            create_user(**args)
    assert create_user("Admin", fresh_email(), None, "H", "ADMIN", allow_admin=True)


def test_new_dealer_profile_is_searchable_and_can_get_requests():
    uid = create_user("Real Dealer", fresh_email(), None, "H", "DEALER")
    did = create_dealer_profile(uid, "Real Metals", 15.3650, 75.1245, 12, 800,
                                {METAL: 99.0, 4: 7.5}, available_days=["WED", "MON"])
    found = {d["dealer_id"]: d for d in fetch_candidates(METAL, 15.3650, 75.1245, 5)}
    d = found[did]
    assert (d["price_per_kg"], d["is_verified"], d["available_days"]) == (99.0, False, ["MON", "WED"])
    assert d["completed_pickups"] == 0 and d["avg_rating"] is None
    rid = create_request(SELLER, new_listing(), did, **WHEN)        # a seller can request the new dealer
    assert row("SELECT price_at_request p FROM requests WHERE request_id=%s", rid)["p"] == Decimal("99.00")
    assert accept_request(rid, uid) == Decimal("99.00")             # and the new dealer can accept


def test_dealer_profile_rules_and_rollback():
    seller_uid = create_user("S", fresh_email(), None, "H", "SELLER")
    with pytest.raises(DatabaseRuleError, match="DEALER user"):
        create_dealer_profile(seller_uid, "x", 15, 75, 5, 100, {METAL: 10})
    uid = create_user("D", fresh_email(), None, "H", "DEALER")
    with pytest.raises(DatabaseRuleError):
        create_dealer_profile(uid, "x", 15, 75, 5, 100, {})
    with pytest.raises(DatabaseRuleError):
        create_dealer_profile(uid, "x", 15, 75, 5, 100, {METAL: 10}, available_days=["FUNDAY"])
    with pytest.raises(DatabaseRuleError):
        create_dealer_profile(uid, "x", 15, 75, 5, 100, {METAL: 10, 999: 5})   # unknown category
    assert row("SELECT COUNT(*) n FROM dealers WHERE user_id=%s", uid)["n"] == 0   # nothing half-saved
    create_dealer_profile(uid, "x", 15, 75, 5, 100, {METAL: 10})
    with pytest.raises(DatabaseRuleError):
        create_dealer_profile(uid, "again", 15, 75, 5, 100, {METAL: 10})     # one profile per user


def test_verify_dealer_unlocks_ewaste():
    uid = create_user("E", fresh_email(), None, "H", "DEALER")
    did = create_dealer_profile(uid, "E-cycle", 15.36, 75.12, 10, 500, {EWASTE: 50})
    lid = new_listing(10, category=EWASTE)
    with pytest.raises(DatabaseRuleError, match="verified"):
        create_request(SELLER, lid, did, **WHEN)
    with pytest.raises(DatabaseRuleError, match="ADMIN"):
        verify_dealer(did, SELLER)
    verify_dealer(did, ADMIN)
    assert create_request(SELLER, lid, did, **WHEN)
    with pytest.raises(Exception):
        verify_dealer(99999999, ADMIN)


# ------------------------------------------------ Riya's requests (20 Dec)
def test_accept_audits_each_auto_cancelled_request():
    lid = new_listing()
    r1 = create_request(SELLER, lid, 1, **WHEN)
    r2 = create_request(SELLER, lid, 2, **WHEN)
    r3 = create_request(SELLER, lid, 3, **WHEN)
    dealer_counter(r3, D3_USER, 37)
    accept_request(r1, D1_USER)
    for rid, was in ((r2, "REQUESTED"), (r3, "COUNTER_OFFER")):
        r = row("SELECT status, cancel_note, cancelled_from FROM requests WHERE request_id=%s", rid)
        assert (r["status"], r["cancel_note"], r["cancelled_from"]) == ("CANCELLED", "Another dealer was accepted", was)
        t = get_timeline(rid, SELLER)
        assert t[-1]["action"] == "REQUEST_CANCELLED" and "another dealer was accepted" in t[-1]["details"]
    assert [e["action"] for e in get_timeline(r1, SELLER)][-1] == "REQUEST_ACCEPTED"


def test_completion_rate_inputs_count_cancel_after_accept():
    uid = create_user("Rate Dealer", fresh_email(), None, "H", "DEALER")
    did = create_dealer_profile(uid, "Rate Metals", 15.3650, 75.1245, 12, 800, {METAL: 30})
    rid = create_request(SELLER, new_listing(), did, **WHEN)            # accepted and paid
    accept_request(rid, uid); mark_picked_up(rid, uid)
    record_weight(rid, uid, 40); seller_confirm_weight(rid, SELLER, True); record_payment(rid, uid)
    rid2 = create_request(SELLER, new_listing(), did, **WHEN)           # accepted, then cancelled
    accept_request(rid2, uid); cancel_request(rid2, SELLER)
    create_request(SELLER, new_listing(), did, **WHEN)                  # only waiting: not counted
    d = {x["dealer_id"]: x for x in fetch_candidates(METAL, 15.3650, 75.1245, 5)}[did]
    assert (d["completed_pickups"], d["accepted_requests"]) == (1, 2)