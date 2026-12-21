"""
routes_dealer.py  -  the dealer's own profile, rates and incoming requests.

    POST /dealer/profile      create the profile (location, radius, capacity, open days)
    GET  /dealer/profile      read it, with current rates and reliability figures
    PATCH /dealer/profile     change any of those fields
    PUT  /dealer/profile      create or replace the profile (same body as POST)
    PUT  /dealer/rates        set the rate per kg for a category (also marks it as accepted)
    GET  /dealer/requests     the dealer's incoming requests (optional ?status=REQUESTED)
    GET  /dealer/opportunities  open listings from sellers that fit this dealer (nearest first)
"""

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError

from .. import api_queries as repo
from ..db import request_connection
from ..domain.models import Dealer
from ..errors import Conflict, InvalidCategory, InvalidDealerData, NotFound
from .deps import require_role
from .schemas import DealerProfileIn, DealerProfilePatch, RateIn
from .serialize import clean, clean_all

router = APIRouter()
only_dealer = require_role("DEALER")


def _validate_profile(business_name, lat, lon, radius, capacity, open_days):
    """Reuse the Dealer model so the profile follows the same rules as the ranking."""
    if not business_name or not business_name.strip():
        raise InvalidDealerData("Business name is required.")
    Dealer(dealer_id=0, lat=lat, lon=lon, service_radius_km=radius, capacity_kg=capacity,
           is_verified=False, rates={}, open_days=frozenset(open_days))


def _own_dealer(conn, user):
    dealer = repo.get_dealer_by_user(conn, user["uid"])
    if not dealer:
        raise NotFound("Create your dealer profile first (POST /dealer/profile).")
    return dealer


def _profile_body(conn, dealer):
    finished, completion, rating = repo.dealer_stats(conn, dealer["dealer_id"])
    body = clean(dealer)
    body["open_days"] = sorted(repo.set_to_days(dealer["available_days"]))
    body["rates"] = clean_all(repo.dealer_rates(conn, dealer["dealer_id"]))
    body["finished_pickups"], body["completion_pct"], body["avg_rating"] = finished, completion, rating
    return body


@router.post("/dealer/profile", status_code=201)
def create_profile(body: DealerProfileIn, user: dict = Depends(only_dealer)):
    _validate_profile(body.business_name, body.latitude, body.longitude,
                      body.service_radius_km, body.capacity_kg, body.open_days)
    with request_connection() as conn:
        try:
            dealer_id = repo.create_dealer(conn, user["uid"], body.business_name.strip(), body.latitude,
                                           body.longitude, body.service_radius_km, body.capacity_kg,
                                           body.open_days)
        except IntegrityError:
            raise Conflict("You already have a dealer profile. Use PATCH to change it.")
        repo.audit(conn, user["uid"], "CREATE_DEALER_PROFILE", "dealer", dealer_id)
        return {"success": True, "dealer": _profile_body(conn, repo.get_dealer(conn, dealer_id))}


@router.put("/dealer/profile")
def save_profile(body: DealerProfileIn, user: dict = Depends(only_dealer)):
    """Create the profile, or replace every field of the existing one (the frontend can always use PUT)."""
    _validate_profile(body.business_name, body.latitude, body.longitude,
                      body.service_radius_km, body.capacity_kg, body.open_days)
    with request_connection() as conn:
        dealer = repo.get_dealer_by_user(conn, user["uid"])
        if dealer is None:
            dealer_id = repo.create_dealer(conn, user["uid"], body.business_name.strip(), body.latitude,
                                           body.longitude, body.service_radius_km, body.capacity_kg,
                                           body.open_days)
            repo.audit(conn, user["uid"], "CREATE_DEALER_PROFILE", "dealer", dealer_id)
        else:
            dealer_id = dealer["dealer_id"]
            repo.update_dealer(conn, dealer_id, business_name=body.business_name.strip(),
                               latitude=body.latitude, longitude=body.longitude,
                               service_radius_km=body.service_radius_km, capacity_kg=body.capacity_kg,
                               open_days=body.open_days)
            repo.audit(conn, user["uid"], "UPDATE_DEALER_PROFILE", "dealer", dealer_id)
        return {"success": True, "dealer": _profile_body(conn, repo.get_dealer(conn, dealer_id))}


@router.get("/dealer/profile")
def get_profile(user: dict = Depends(only_dealer)):
    with request_connection() as conn:
        return {"success": True, "dealer": _profile_body(conn, _own_dealer(conn, user))}


@router.patch("/dealer/profile")
def patch_profile(body: DealerProfilePatch, user: dict = Depends(only_dealer)):
    with request_connection() as conn:
        dealer = _own_dealer(conn, user)
        merged = dict(
            business_name=body.business_name if body.business_name is not None else dealer["business_name"],
            latitude=body.latitude if body.latitude is not None else float(dealer["latitude"]),
            longitude=body.longitude if body.longitude is not None else float(dealer["longitude"]),
            service_radius_km=body.service_radius_km if body.service_radius_km is not None
            else float(dealer["service_radius_km"]),
            capacity_kg=body.capacity_kg if body.capacity_kg is not None else float(dealer["capacity_kg"]),
            open_days=body.open_days if body.open_days is not None
            else repo.set_to_days(dealer["available_days"]))
        _validate_profile(merged["business_name"], merged["latitude"], merged["longitude"],
                          merged["service_radius_km"], merged["capacity_kg"], merged["open_days"])
        repo.update_dealer(conn, dealer["dealer_id"], business_name=merged["business_name"].strip(),
                           latitude=merged["latitude"], longitude=merged["longitude"],
                           service_radius_km=merged["service_radius_km"],
                           capacity_kg=merged["capacity_kg"],
                           open_days=merged["open_days"])
        repo.audit(conn, user["uid"], "UPDATE_DEALER_PROFILE", "dealer", dealer["dealer_id"])
        return {"success": True, "dealer": _profile_body(conn, repo.get_dealer(conn, dealer["dealer_id"]))}


@router.put("/dealer/rates")
def put_rate(body: RateIn, user: dict = Depends(only_dealer)):
    if body.rate_per_kg <= 0:
        raise InvalidDealerData("Rate per kg must be above 0.")
    with request_connection() as conn:
        dealer = _own_dealer(conn, user)
        category = repo.get_category_by_name(conn, body.category)
        if not category or not category["is_active"]:
            raise InvalidCategory("Unknown or inactive category.", category=body.category)
        repo.set_rate(conn, dealer["dealer_id"], category["category_id"], body.rate_per_kg)
        repo.audit(conn, user["uid"], "SET_RATE", "dealer", dealer["dealer_id"],
                   f"{body.category}={body.rate_per_kg}")
        return {"success": True, "rates": clean_all(repo.dealer_rates(conn, dealer["dealer_id"]))}


@router.get("/dealer/requests")
def incoming_requests(status: Optional[str] = None, user: dict = Depends(only_dealer)):
    with request_connection() as conn:
        dealer = _own_dealer(conn, user)
        return {"success": True,
                "requests": clean_all(repo.list_dealer_requests(conn, dealer["dealer_id"], status))}


@router.get("/dealer/opportunities")
def dealer_opportunities(user=Depends(only_dealer)):
    """Sellers' open listings this dealer could serve (material, distance, capacity all fit)."""
    with request_connection() as conn:
        dealer = _own_dealer(conn, user)
        rows = repo.dealer_opportunities(conn, dealer)
    return {"success": True, "listings": clean_all(rows), "count": len(rows)}
