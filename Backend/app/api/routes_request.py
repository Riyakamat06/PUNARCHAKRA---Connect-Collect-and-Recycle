"""
routes_request.py  -  the request workflow: ask dealers, negotiate, pick up, pay, rate.

THE WORKFLOW (every status change is checked by services/workflow.py)

    Seller  POST /listings/{id}/requests        ask up to 10 dealers  -> REQUESTED
    Dealer  POST /requests/{id}/accept          -> ACCEPTED   (or the seller accepts a counter-offer)
    Dealer  POST /requests/{id}/reject          -> REJECTED   (or the seller rejects a counter-offer)
    Dealer  POST /requests/{id}/counter         -> COUNTER_OFFER (only ONE round)
    Seller  POST /requests/{id}/withdraw        -> CANCELLED  (while REQUESTED / COUNTER_OFFER)
    Seller or dealer  POST /requests/{id}/cancel  ACCEPTED -> CANCELLED
    Dealer  POST /requests/{id}/pickup          ACCEPTED -> PICKED_UP, enters the actual weight
    Seller  POST /requests/{id}/weight-response  Agree or Disagree with that weight
    Dealer  POST /requests/{id}/payment         PICKED_UP -> PAID  (only if the payment gate allows)
    Seller  POST /requests/{id}/rating          1 to 5 stars after PAID
    Any member:  GET /requests, GET /requests/{id}

Each action runs inside ONE database transaction (see db.py): all its changes are
saved together or none is.
"""

from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError

from .. import config
from .. import repository as repo
from ..db import request_connection
from ..errors import (Conflict, InvalidRequest, InvalidWeight, NotFound,
                      PaymentNotAllowed, RoleNotAllowed)
from ..services.ranking_service import rank_dealers
from ..services.weight_service import (AdminDecision, PaymentGate, SellerResponse,
                                       check_weight_mismatch, payment_amount, payment_gate)
from ..services.workflow import Role, Status, check_transition
from .deps import current_user, require_role
from .routes_listing import check_pickup_date, listing_from_row, own_listing
from .schemas import (CounterIn, NoteIn, PickupIn, RatingIn, RequestsIn,
                      WeightResponseIn)
from .serialize import clean, clean_all

router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_as_member(conn, request_id, user, lock=True):
    """Load a request and say which ROLE the caller plays in it.

    A seller may only touch requests on their own listings, a dealer only their
    own requests. Anybody else gets 403 (an administrator may see all).
    """
    req = repo.get_request(conn, request_id, lock=lock)
    if not req:
        raise NotFound("Request not found.")
    role = user["role"]
    is_member = (role == "ADMIN"
                 or (role == "SELLER" and req["seller_id"] == user["uid"])
                 or (role == "DEALER" and req["dealer_user_id"] == user["uid"]))
    if not is_member:
        raise RoleNotAllowed("You are not part of this request.")
    return req, Role(role)


def _details(conn, request_id, user):
    req, _ = load_as_member(conn, request_id, user, lock=False)
    body = clean(req)
    body["weight_record"] = clean(repo.get_weight_record(conn, request_id))
    body["mismatch_review"] = clean(repo.get_review(conn, request_id))
    body["payment"] = clean(repo.get_payment(conn, request_id))
    body["rating"] = clean(repo.get_rating(conn, request_id))
    return body


def _cancel(conn, req, role, note, user):
    """Shared by withdraw and cancel: set CANCELLED and free the listing if it was assigned."""
    check_transition(Status(req["status"]), Status.CANCELLED, role)
    repo.update_request(conn, req["request_id"], status="CANCELLED",
                        cancelled_from=req["status"], cancel_note=note)
    if req["status"] == "ACCEPTED":
        repo.set_listing_status(conn, req["listing_id"], "OPEN")
    repo.audit(conn, user["uid"], "CANCEL_REQUEST", "request", req["request_id"], req["status"])


# ---------------------------------------------------------------------------
# Ask dealers
# ---------------------------------------------------------------------------

@router.post("/listings/{listing_id}/requests", status_code=201)
def ask_dealers(listing_id: int, body: RequestsIn, user: dict = Depends(require_role("SELLER"))):
    if not 1 <= len(set(body.dealer_ids)) <= config.MAX_DEALERS_PER_REQUEST:
        raise InvalidRequest(f"Choose 1 to {config.MAX_DEALERS_PER_REQUEST} dealers.")
    if body.window_end <= body.window_start:
        raise InvalidRequest("The pickup window must end after it starts.")

    with request_connection() as conn:
        listing = own_listing(conn, listing_id, user, lock=True)
        if listing["status"] != "OPEN":
            raise Conflict("This listing is no longer open.", status=listing["status"])
        check_pickup_date(listing["preferred_date"])

        # Only dealers that PASS the hard filters may be asked (material, distance,
        # capacity, e-waste verification). The ranking code decides, not the client.
        domain = listing_from_row(listing)
        dealers = repo.load_dealers_for_search(conn, listing["category_id"], listing["category"],
                                               domain.lat, domain.lon, domain.search_km)
        eligible = {r.dealer_id for r in rank_dealers(dealers, domain, k=max(len(dealers), 1)).results}

        created, skipped = [], []
        for dealer_id in dict.fromkeys(body.dealer_ids):     # keeps order, drops repeats
            if dealer_id not in eligible:
                skipped.append({"dealer_id": dealer_id, "reason": "NOT_ELIGIBLE"})
                continue
            rate = repo.current_rate(conn, dealer_id, listing["category_id"])
            request_id = repo.create_request(conn, listing_id, dealer_id, rate, listing["preferred_date"],
                                             body.window_start, body.window_end)
            if request_id is None:
                skipped.append({"dealer_id": dealer_id, "reason": "ALREADY_REQUESTED"})
            else:
                created.append(request_id)
                repo.audit(conn, user["uid"], "CREATE_REQUEST", "request", request_id)
        if not created:
            raise InvalidRequest("No request was created.", skipped=skipped)
        return {"success": True, "created_request_ids": created, "skipped": skipped}


# ---------------------------------------------------------------------------
# Negotiation: accept, reject, counter, withdraw, cancel
# ---------------------------------------------------------------------------

@router.post("/requests/{request_id}/accept")
def accept(request_id: int, user: dict = Depends(current_user)):
    with request_connection() as conn:
        req, role = load_as_member(conn, request_id, user)
        check_transition(Status(req["status"]), Status.ACCEPTED, role)
        # Lock the listing row so two accepts for the same listing are handled one
        # after the other. The UNIQUE index on requests.active_listing_id is the
        # final safety net if two get through at the same instant.
        listing = repo.get_listing(conn, req["listing_id"], lock=True)
        if listing["status"] != "OPEN":
            raise Conflict("This listing already has an accepted request.", listing_id=req["listing_id"])
        agreed = req["counter_rate"] if req["status"] == "COUNTER_OFFER" else req["offered_rate"]
        try:
            repo.update_request(conn, request_id, status="ACCEPTED", agreed_rate=agreed)
        except IntegrityError:
            raise Conflict("This listing already has an accepted request.", listing_id=req["listing_id"])
        repo.set_listing_status(conn, req["listing_id"], "ASSIGNED")
        repo.audit(conn, user["uid"], "ACCEPT_REQUEST", "request", request_id)
        return {"success": True, "request": _details(conn, request_id, user)}


@router.post("/requests/{request_id}/reject")
def reject(request_id: int, user: dict = Depends(current_user)):
    with request_connection() as conn:
        req, role = load_as_member(conn, request_id, user)
        check_transition(Status(req["status"]), Status.REJECTED, role)
        repo.update_request(conn, request_id, status="REJECTED")
        repo.audit(conn, user["uid"], "REJECT_REQUEST", "request", request_id)
        return {"success": True, "request": _details(conn, request_id, user)}


@router.post("/requests/{request_id}/counter")
def counter(request_id: int, body: CounterIn, user: dict = Depends(require_role("DEALER"))):
    if body.counter_rate <= 0:
        raise InvalidRequest("The counter rate must be above 0.")
    with request_connection() as conn:
        req, role = load_as_member(conn, request_id, user)
        check_transition(Status(req["status"]), Status.COUNTER_OFFER, role)   # one round only
        repo.update_request(conn, request_id, status="COUNTER_OFFER", counter_rate=body.counter_rate)
        repo.audit(conn, user["uid"], "COUNTER_OFFER", "request", request_id, str(body.counter_rate))
        return {"success": True, "request": _details(conn, request_id, user)}


@router.post("/requests/{request_id}/withdraw")
def withdraw(request_id: int, user: dict = Depends(require_role("SELLER"))):
    with request_connection() as conn:
        req, role = load_as_member(conn, request_id, user)
        if req["status"] not in ("REQUESTED", "COUNTER_OFFER"):
            raise Conflict("Only a waiting request can be withdrawn. Use cancel for an accepted one.",
                           status=req["status"])
        _cancel(conn, req, role, "Withdrawn by seller", user)
        return {"success": True, "request": _details(conn, request_id, user)}


@router.post("/requests/{request_id}/cancel")
def cancel(request_id: int, body: NoteIn, user: dict = Depends(require_role("SELLER", "DEALER"))):
    with request_connection() as conn:
        req, role = load_as_member(conn, request_id, user)
        # After PICKED_UP only the administrator can cancel (BR-15), through the
        # mismatch review. check_transition raises 403 for a seller or dealer.
        _cancel(conn, req, role, body.note, user)
        return {"success": True, "request": _details(conn, request_id, user)}


# ---------------------------------------------------------------------------
# Pickup, weight confirmation, payment, rating
# ---------------------------------------------------------------------------

@router.post("/requests/{request_id}/pickup")
def pickup(request_id: int, body: PickupIn, user: dict = Depends(require_role("DEALER"))):
    with request_connection() as conn:
        req, role = load_as_member(conn, request_id, user)
        check_transition(Status(req["status"]), Status.PICKED_UP, role)
        check = check_weight_mismatch(req["listing_weight_kg"], body.actual_kg)
        repo.create_weight_record(conn, request_id, req["listing_weight_kg"], body.actual_kg,
                                  check.difference_pct, check.is_mismatch)
        repo.update_request(conn, request_id, status="PICKED_UP")
        if check.is_mismatch:                                   # BR-20: goes to the administrator
            repo.create_review(conn, request_id, "ABOVE_LIMIT")
        repo.audit(conn, user["uid"], "PICKUP", "request", request_id, f"{body.actual_kg} kg")
        result = _details(conn, request_id, user)
        if check.is_mismatch:
            result["warnings"] = [{"code": "WEIGHT_MISMATCH",
                                   "message": f"Weight differs by {check.difference_pct}% "
                                              f"(limit {config.MISMATCH_LIMIT_PERCENT}%). "
                                              "The administrator will review it."}]
        return {"success": True, "request": result}


@router.post("/requests/{request_id}/weight-response")
def weight_response(request_id: int, body: WeightResponseIn, user: dict = Depends(require_role("SELLER"))):
    with request_connection() as conn:
        req, _ = load_as_member(conn, request_id, user)
        record = repo.get_weight_record(conn, request_id)
        if req["status"] != "PICKED_UP" or not record:
            raise Conflict("There is no weight to confirm for this request.", status=req["status"])
        if record["seller_response"] is not None:
            raise Conflict("You have already answered.", answer=record["seller_response"])
        repo.set_seller_response(conn, request_id, body.response)
        if body.response == "DISAGREE" and not repo.get_review(conn, request_id):
            repo.create_review(conn, request_id, "SELLER_DISAGREED")
        repo.audit(conn, user["uid"], "WEIGHT_RESPONSE", "request", request_id, body.response)
        return {"success": True, "request": _details(conn, request_id, user)}


@router.post("/requests/{request_id}/payment")
def record_payment(request_id: int, user: dict = Depends(require_role("DEALER"))):
    """RECORD the payment (nothing is processed online)."""
    with request_connection() as conn:
        req, role = load_as_member(conn, request_id, user)
        check_transition(Status(req["status"]), Status.PAID, role)
        record = repo.get_weight_record(conn, request_id)
        review = repo.get_review(conn, request_id)
        gate = payment_gate(
            is_mismatch=bool(record["is_mismatch"]),
            seller_response=SellerResponse(record["seller_response"]) if record["seller_response"] else None,
            admin_decision=AdminDecision(review["decision"]) if review and review["decision"] else None)
        if gate is not PaymentGate.ALLOWED:
            raise PaymentNotAllowed("Payment cannot be recorded yet.", gate=gate.value)
        amount = payment_amount(record["actual_kg"], req["agreed_rate"])    # exact Decimal arithmetic
        repo.create_payment(conn, request_id, record["actual_kg"], req["agreed_rate"], amount)
        repo.update_request(conn, request_id, status="PAID")
        repo.set_listing_status(conn, req["listing_id"], "CLOSED")
        repo.audit(conn, user["uid"], "RECORD_PAYMENT", "request", request_id, str(amount))
        return {"success": True, "request": _details(conn, request_id, user)}


@router.post("/requests/{request_id}/rating", status_code=201)
def rate_dealer(request_id: int, body: RatingIn, user: dict = Depends(require_role("SELLER"))):
    if not 1 <= body.stars <= 5:
        raise InvalidRequest("Stars must be from 1 to 5.", stars=body.stars)
    with request_connection() as conn:
        req, _ = load_as_member(conn, request_id, user)
        if req["status"] != "PAID":
            raise Conflict("You can rate a dealer only after the payment is recorded.", status=req["status"])
        try:
            repo.create_rating(conn, request_id, req["dealer_id"], user["uid"], body.stars, body.review)
        except IntegrityError:
            raise Conflict("You have already rated this pickup.")
        repo.audit(conn, user["uid"], "RATE_DEALER", "request", request_id, str(body.stars))
        return {"success": True, "request": _details(conn, request_id, user)}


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
