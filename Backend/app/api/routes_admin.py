"""
routes_admin.py  -  the administrator's tools (Engine 3).

    GET  /admin/reviews                   weight cases waiting for a decision (?all=true for history)
    POST /admin/reviews/{request_id}      decide: APPROVE_DEALER_WEIGHT or CANCEL_PICKUP (note required)
    POST /admin/dealers/{dealer_id}/verify    mark a dealer Verified (needed for e-waste)
    GET  /admin/weights/{profile}         the ranking weights of a profile
    PUT  /admin/weights/{profile}         change them (the four must add up to 100)
    GET  /admin/categories                all categories
    PATCH /admin/categories/{id}          switch a category on or off
    GET  /admin/audit                     the latest audit-log lines

The administrator has ONLY two choices on a flagged weight (BR-20): approve the
dealer's weight, or cancel the pickup with a note. Nothing else can be edited.
"""

from fastapi import APIRouter, Depends

from .. import config
from .. import repository as repo
from ..db import request_connection
from ..errors import Conflict, InvalidRequest, NotFound, WeightsInvalid
from ..services.ranking_service import resolve_weights
from ..services.workflow import Role, Status, check_transition
from .deps import require_role
from .schemas import CategoryActiveIn, DecisionIn, WeightsIn
from .serialize import clean, clean_all

router = APIRouter(prefix="/admin")
only_admin = require_role("ADMIN")


@router.get("/reviews")
def list_reviews(all: bool = False, user: dict = Depends(only_admin)):
    with request_connection() as conn:
        return {"success": True, "reviews": clean_all(repo.list_reviews(conn, pending_only=not all))}


@router.post("/reviews/{request_id}")
def decide(request_id: int, body: DecisionIn, user: dict = Depends(only_admin)):
    with request_connection() as conn:
        req = repo.get_request(conn, request_id, lock=True)
        review = repo.get_review(conn, request_id)
        if not req or not review:
            raise NotFound("No mismatch review for this request.")
        if review["decision"] is not None:
            raise Conflict("This case has already been decided.", decision=review["decision"])

        if body.decision == "CANCEL_PICKUP":
            if not body.note or not body.note.strip():
                raise InvalidRequest("A note is required when cancelling a pickup.")
            check_transition(Status(req["status"]), Status.CANCELLED, Role.ADMIN)   # BR-15
            repo.update_request(conn, request_id, status="CANCELLED",
                                cancelled_from=req["status"], cancel_note=body.note.strip())
            repo.set_listing_status(conn, req["listing_id"], "OPEN")
        # For APPROVE_DEALER_WEIGHT nothing else changes: the payment gate now allows the
        # dealer to record the payment.
        repo.decide_review(conn, request_id, body.decision, user["uid"], body.note)
        repo.audit(conn, user["uid"], "DECIDE_REVIEW", "request", request_id, body.decision)
        return {"success": True, "review": clean(repo.get_review(conn, request_id)),
                "request_status": repo.get_request(conn, request_id)["status"]}


@router.post("/dealers/{dealer_id}/verify")
def verify_dealer(dealer_id: int, user: dict = Depends(only_admin)):
    with request_connection() as conn:
        if not repo.get_dealer(conn, dealer_id):
            raise NotFound("Dealer not found.")
        repo.set_dealer_verified(conn, dealer_id, True)
        repo.audit(conn, user["uid"], "VERIFY_DEALER", "dealer", dealer_id)
        return {"success": True, "dealer": clean(repo.get_dealer(conn, dealer_id))}


@router.get("/weights/{profile}")
def get_weights(profile: str, user: dict = Depends(only_admin)):
    with request_connection() as conn:
        weights = repo.get_profile_weights(conn, profile)
        if weights is None:
            raise NotFound("Unknown ranking profile.", profile=profile)
        return {"success": True, "profile": profile, "weights": weights}


@router.put("/weights/{profile}")
def put_weights(profile: str, body: WeightsIn, user: dict = Depends(only_admin)):
    if profile not in config.WEIGHT_PROFILES:
        raise NotFound("Unknown ranking profile.", profile=profile)
    weights = body.model_dump()
    resolve_weights(weights=weights)            # raises WeightsInvalid unless they add up to 100
    with request_connection() as conn:
        repo.set_profile_weights(conn, profile, weights)
        repo.audit(conn, user["uid"], "CHANGE_WEIGHTS", "ranking_weights", None, f"{profile}: {weights}")
        return {"success": True, "profile": profile, "weights": repo.get_profile_weights(conn, profile)}


@router.get("/categories")
def all_categories(user: dict = Depends(only_admin)):
    with request_connection() as conn:
        return {"success": True, "categories": clean_all(repo.list_categories(conn))}


@router.patch("/categories/{category_id}")
def toggle_category(category_id: int, body: CategoryActiveIn, user: dict = Depends(only_admin)):
    with request_connection() as conn:
        repo.set_category_active(conn, category_id, body.is_active)
        repo.audit(conn, user["uid"], "SET_CATEGORY_ACTIVE", "category", category_id, str(body.is_active))
        return {"success": True, "categories": clean_all(repo.list_categories(conn))}


@router.get("/audit")
def audit_log(limit: int = 100, user: dict = Depends(only_admin)):
    with request_connection() as conn:
        return {"success": True, "log": clean_all(repo.list_audit(conn, min(max(limit, 1), 500)))}
