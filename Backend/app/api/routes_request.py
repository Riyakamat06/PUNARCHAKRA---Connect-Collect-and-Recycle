"""
routes_request.py  -  the request workflow: ask dealers, negotiate, pick up, pay, rate.

THE WORKFLOW (every status change is checked by services/workflow.py)

    Seller  POST /listings/{id}/requests        ask up to 10 dealers  -> REQUESTED
    Dealer  POST /requests/{id}/accept          -> ACCEPTED   (or the seller accepts a counter-offer)
    Dealer  POST /requests/{id}/reject          -> REJECTED   (or the seller rejects a counter-offer)
    Dealer  POST /requests/{id}/counter         -> COUNTER_OFFER (only ONE round)
    Seller  POST /requests/{id}/withdraw        -> CANCELLED  (while REQUESTED / COUNTER_OFFER)
    Seller or dealer  POST /requests/{id}/cancel  ACCEPTED -> CANCELLED (with a note)
    Dealer  POST /requests/{id}/pickup          ACCEPTED -> PICKED_UP, enters the actual weight
    Seller  POST /requests/{id}/weight-response  Agree or Disagree with that weight
    Dealer  POST /requests/{id}/payment         PICKED_UP -> PAID  (only if the payment gate allows)
    Seller  POST /requests/{id}/rating          1 to 5 stars after PAID
    Seller or dealer  GET/POST /requests/{id}/messages   the chat of one request
    Any member:  GET /requests/{id}/timeline    every step of the request
    Any member:  GET /requests, GET /requests/{id}

HOW A CHANGE IS MADE
    1. read the request and check who is calling and whether the status move is allowed
       (Engine 2: services/workflow.py, services/weight_service.py, services/payment_service.py);
    2. make the change with Ananya's repository function (Engine 1). It is ONE database
       transaction with an audit row, and the database triggers check the rules again;
    3. read the request again and return it.
    The read steps use their own short connection, so no lock is held while Ananya's
    function runs.
"""

from fastapi import APIRouter, Depends

from .. import api_queries as repo
from .. import config
from ..db import request_connection
from ..errors import (Conflict, InvalidRequest, NotFound, PaymentNotAllowed,
                      RoleNotAllowed)
from ..repository import repository as core            # Ananya's functions (Engine 1)
from ..services.payment_service import check_message, check_message_allowed, check_payment_method
from ..services.ranking_service import rank_dealers
from ..services.weight_service import (AdminDecision, PaymentGate, SellerResponse,
                                       check_weight_mismatch, payment_gate)
from ..services.workflow import Role, Status, check_transition
from .deps import current_user, require_role
from .routes_listing import check_pickup_date, listing_from_row, own_listing
from .schemas import (CounterIn, MessageIn, NoteIn, PaymentIn, PickupIn, RatingIn,
                      RequestsIn, WeightResponseIn)
from .serialize import clean, clean_all

router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_as_member(conn, request_id, user):
    """Load a request and say which ROLE the caller plays in it.

    A seller may only touch requests on their own listings, a dealer only their
    own requests. Anybody else gets 403 (an administrator may see all).
    """
    req = repo.get_request(conn, request_id)
    if not req:
        raise NotFound("Request not found.")
    role = user["role"]
    is_member = (role == "ADMIN"
                 or (role == "SELLER" and req["seller_id"] == user["uid"])
                 or (role == "DEALER" and req["dealer_user_id"] == user["uid"]))
    if not is_member:
        raise RoleNotAllowed("You are not part of this request.")
    return req, Role(role)


def read_member_request(request_id, user):
    """Step 1 of every change: load the request with its own short connection."""
    with request_connection() as conn:
        return load_as_member(conn, request_id, user)


def _details(conn, request_id, user):
    req, _ = load_as_member(conn, request_id, user)
    body = clean(req)
    body["weight_record"] = clean(repo.get_weight_record(conn, request_id))
    body["mismatch_review"] = clean(repo.get_review(conn, request_id))
    body["payment"] = clean(repo.get_payment(conn, request_id))
    body["rating"] = clean(repo.get_rating(conn, request_id))
    return body


def reply(request_id, user, **extra):
    """Step 3 of every change: read the request again and return it."""
    with request_connection() as conn:
        body = _details(conn, request_id, user)
    body.update(extra)
    return {"success": True, "request": body}


# ---------------------------------------------------------------------------
# Ask dealers
# ---------------------------------------------------------------------------

@router.post("/listings/{listing_id}/requests", status_code=201)
def ask_dealers(listing_id: int, body: RequestsIn, user: dict = Depends(require_role("SELLER"))):
    if not 1 <= len(set(body.dealer_ids)) <= config.MAX_DEALERS_PER_REQUEST:
        raise InvalidRequest(f"Choose 1 to {config.MAX_DEALERS_PER_REQUEST} dealers.")
    if body.window_end <= body.window_start:
        raise InvalidRequest("The pickup window must end after it starts.")
    if body.profile not in config.WEIGHT_PROFILES:
        raise InvalidRequest(f"Unknown ranking profile: {body.profile}.", profile=body.profile)

    with request_connection() as conn:
        listing = own_listing(conn, listing_id, user)
        if listing["status"] != "OPEN":
            raise Conflict("This listing is no longer open.", status=listing["status"])
        check_pickup_date(listing["preferred_date"])
        already = {d for d in dict.fromkeys(body.dealer_ids) if repo.existing_request(conn, listing_id, d)}

    # Only dealers that PASS the hard filters may be asked (material, distance,
    # capacity, e-waste verification). The ranking code decides, not the client.
    domain = listing_from_row(listing)
    dealers = repo.search_dealers(listing["category"], listing["category_id"],
                                  domain.lat, domain.lon, domain.search_km)
    ranked = rank_dealers(dealers, domain, profile=body.profile,
                          weights=repo.ranking_weights(body.profile), k=max(len(dealers), 1)).results
    by_id = {r.dealer_id: r for r in ranked}

    created, skipped = [], []
    for dealer_id in dict.fromkeys(body.dealer_ids):           # keeps order, drops repeats
        if dealer_id not in by_id:
            skipped.append({"dealer_id": dealer_id, "reason": "NOT_ELIGIBLE"})
        elif dealer_id in already:
            skipped.append({"dealer_id": dealer_id, "reason": "ALREADY_REQUESTED"})
        else:
            hit = by_id[dealer_id]
            created.append(core.create_request(
                user["uid"], listing_id, dealer_id, listing["preferred_date"],
                body.window_start, body.window_end, ranking_profile=body.profile.upper(),
                rank_position=hit.rank if hit.rank <= config.TOP_K else None,
                score_snapshot=round(hit.score, 4)))
    if not created:
        raise InvalidRequest("No request was created.", skipped=skipped)
    return {"success": True, "created_request_ids": created, "skipped": skipped}


# ---------------------------------------------------------------------------
# Negotiation: accept, reject, counter, withdraw, cancel
# ---------------------------------------------------------------------------

@router.post("/requests/{request_id}/accept")
def accept(request_id: int, user: dict = Depends(current_user)):
    req, role = read_member_request(request_id, user)
    check_transition(Status(req["status"]), Status.ACCEPTED, role)
    # sp_accept_request locks the listing and the request, sets the agreed price (the
    # counter price when the seller accepts a counter-offer), assigns the listing and
    # cancels every other waiting request on it (SRS FR-18). If two dealers accept at
    # the same moment only one wins; the other gets a 409.
    core.accept_request(request_id, user["uid"])
    return reply(request_id, user)


@router.post("/requests/{request_id}/reject")
def reject(request_id: int, user: dict = Depends(current_user)):
    req, role = read_member_request(request_id, user)
    check_transition(Status(req["status"]), Status.REJECTED, role)
    if role is Role.SELLER:                                    # the seller refuses a counter-offer
        core.seller_reject_counter(request_id, user["uid"])
    else:
        core.dealer_reject(request_id, user["uid"])
    return reply(request_id, user)


@router.post("/requests/{request_id}/counter")
def counter(request_id: int, body: CounterIn, user: dict = Depends(require_role("DEALER"))):
    if body.counter_rate <= 0:
        raise InvalidRequest("The counter rate must be above 0.")
    req, role = read_member_request(request_id, user)
    check_transition(Status(req["status"]), Status.COUNTER_OFFER, role)       # one round only
    core.dealer_counter(request_id, user["uid"], body.counter_rate, body.note)   # also writes the chat card
    return reply(request_id, user)


@router.post("/requests/{request_id}/withdraw")
def withdraw(request_id: int, user: dict = Depends(require_role("SELLER"))):
    req, role = read_member_request(request_id, user)
    if req["status"] not in ("REQUESTED", "COUNTER_OFFER"):
        raise Conflict("Only a waiting request can be withdrawn. Use cancel for an accepted one.",
                       status=req["status"])
    check_transition(Status(req["status"]), Status.CANCELLED, role)
    core.cancel_request(request_id, user["uid"], "Withdrawn by seller")
    return reply(request_id, user)


@router.post("/requests/{request_id}/cancel")
def cancel(request_id: int, body: NoteIn, user: dict = Depends(require_role("SELLER", "DEALER", "ADMIN"))):
    req, role = read_member_request(request_id, user)
    # After PICKED_UP only the administrator can cancel (BR-15): the administrator uses this
    # same call (with a note), or the weight review for a flagged weight.
    # check_transition raises 403 for a seller or dealer.
    check_transition(Status(req["status"]), Status.CANCELLED, role)
    if role is Role.ADMIN and not (body.note or "").strip():
        raise InvalidRequest("A note is required when the administrator cancels a request.")
    core.cancel_request(request_id, user["uid"], body.note)
    return reply(request_id, user)


# ---------------------------------------------------------------------------
# Pickup, weight confirmation, payment, rating
# ---------------------------------------------------------------------------

@router.post("/requests/{request_id}/pickup")
def pickup(request_id: int, body: PickupIn, user: dict = Depends(require_role("DEALER"))):
    req, role = read_member_request(request_id, user)
    check_transition(Status(req["status"]), Status.PICKED_UP, role)
    check = check_weight_mismatch(req["listing_weight_kg"], body.actual_kg)   # also rejects a bad weight
    core.mark_picked_up(request_id, user["uid"])
    core.record_weight(request_id, user["uid"], body.actual_kg)    # the database works out the 10% rule too
    warnings = []
    if check.is_mismatch:                                          # BR-20: goes to the administrator
        warnings.append({"code": "WEIGHT_MISMATCH",
                         "message": f"Weight differs by {check.difference_pct}% "
                                    f"(limit {config.MISMATCH_LIMIT_PERCENT}%). "
                                    "The administrator will review it."})
    result = reply(request_id, user)
    result["warnings"] = warnings                                   # top level, like the listing response
    return result


@router.post("/requests/{request_id}/weight-response")
def weight_response(request_id: int, body: WeightResponseIn, user: dict = Depends(require_role("SELLER"))):
    with request_connection() as conn:
        req, _ = load_as_member(conn, request_id, user)
        record = repo.get_weight_record(conn, request_id)
    if req["status"] != "PICKED_UP" or not record:
        raise Conflict("There is no weight to confirm for this request.", status=req["status"])
    if record["seller_response"] is not None:
        raise Conflict("You have already answered.", answer=record["seller_response"])
    core.seller_confirm_weight(request_id, user["uid"], body.response == "AGREE")
    return reply(request_id, user)


@router.post("/requests/{request_id}/payment")
def record_payment(request_id: int, body: PaymentIn, user: dict = Depends(require_role("DEALER"))):
    """RECORD the payment (nothing is processed online): method, optional reference, amount."""
    check_payment_method(body.method, body.reference)
    with request_connection() as conn:
        req, role = load_as_member(conn, request_id, user)
        check_transition(Status(req["status"]), Status.PAID, role)
        record = repo.get_weight_record(conn, request_id)
        review = repo.get_review(conn, request_id)
    if not record:
        raise PaymentNotAllowed("Payment cannot be recorded yet.", gate="WAITING_FOR_WEIGHT")
    gate = payment_gate(
        is_mismatch=bool(record["is_mismatch"]),
        seller_response=SellerResponse(record["seller_response"]) if record["seller_response"] else None,
        admin_decision=AdminDecision(review["decision"]) if review and review["decision"] else None)
    if gate is not PaymentGate.ALLOWED:
        raise PaymentNotAllowed("Payment cannot be recorded yet.", gate=gate.value)
    # Amount = actual weight x agreed rate, worked out and checked again by the database.
    core.record_payment(request_id, user["uid"], body.method, (body.reference or "").strip() or None)
    return reply(request_id, user)


@router.post("/requests/{request_id}/rating", status_code=201)
def rate_dealer(request_id: int, body: RatingIn, user: dict = Depends(require_role("SELLER"))):
    if not 1 <= body.stars <= 5:
        raise InvalidRequest("Stars must be from 1 to 5.", stars=body.stars)
    req, _ = read_member_request(request_id, user)
    if req["status"] != "PAID":
        raise Conflict("You can rate a dealer only after the payment is recorded.", status=req["status"])
    with request_connection() as conn:
        if repo.get_rating(conn, request_id):
            raise Conflict("You have already rated this pickup.")
    core.add_rating(request_id, user["uid"], body.stars, body.review)
    return reply(request_id, user)


# ---------------------------------------------------------------------------
# Chat and timeline
# ---------------------------------------------------------------------------

@router.get("/requests/{request_id}/messages")
def get_messages(request_id: int, user: dict = Depends(current_user)):
    read_member_request(request_id, user)
    messages = clean_all(core.list_messages(request_id, user["uid"]))
    for m in messages:                       # counter_rate = same number as amount_per_kg (COUNTER messages)
        m["counter_rate"] = m.get("amount_per_kg")
    return {"success": True, "messages": messages}


@router.post("/requests/{request_id}/messages", status_code=201)
def post_message(request_id: int, body: MessageIn, user: dict = Depends(require_role("SELLER", "DEALER"))):
    text = check_message(body.body)
    req, _ = read_member_request(request_id, user)
    check_message_allowed(req["status"])
    return {"success": True, "message_id": core.add_message(request_id, user["uid"], text)}


@router.get("/requests/{request_id}/timeline")
def get_timeline(request_id: int, user: dict = Depends(current_user)):
    read_member_request(request_id, user)
    events = clean_all(core.get_timeline(request_id, user["uid"]))
    return {"success": True, "events": events, "timeline": events}   # same list under both names


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

@router.get("/requests")
def my_requests(user: dict = Depends(current_user)):
    with request_connection() as conn:
        if user["role"] == "SELLER":
            rows = repo.list_seller_requests(conn, user["uid"])
        elif user["role"] == "DEALER":
            dealer = repo.get_dealer_by_user(conn, user["uid"])
            rows = repo.list_dealer_requests(conn, dealer["dealer_id"]) if dealer else []
        else:
            raise RoleNotAllowed("Administrators use /admin routes.")
        return {"success": True, "requests": clean_all(rows)}


@router.get("/requests/{request_id}")
def get_request(request_id: int, user: dict = Depends(current_user)):
    with request_connection() as conn:
        return {"success": True, "request": _details(conn, request_id, user)}
