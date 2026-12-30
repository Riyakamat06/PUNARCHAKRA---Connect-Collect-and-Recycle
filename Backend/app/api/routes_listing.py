"""
routes_listing.py  -  the seller's listings, photo upload and the dealer search.

    POST /uploads                    upload one photo, get its path back
    POST /listings                   create a listing (1 to 3 photos required)
    GET  /listings                   my listings
    GET  /listings/{id}              one listing with its photos
    GET  /listings/{id}/dealers      SEARCH: the ranked dealers for this listing
                                     (?profile=best_price | nearest_trusted, ?k=10)

This is where the three engines meet:
    Engine 1 (repository.py) loads dealers and weights from MySQL,
    Engine 2 (ranking_service.py) filters, scores and ranks them,
    Engine 3 (this file) checks the user and returns the JSON.
"""

import os
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile

from .. import config
from .. import api_queries as repo
from ..db import request_connection
from ..repository import repository as core
from ..domain.models import Listing
from ..errors import (InvalidCategory, InvalidPhotos, InvalidPickupDate,
                      InvalidRequest, NotFound, RoleNotAllowed)
from ..errors import DuplicateListing
from ..services.duplicate_service import ListingRecord, build_index, find_duplicate
from ..services.ranking_service import rank_dealers
from .deps import require_role
from .schemas import ListingIn
from .serialize import clean, clean_all

router = APIRouter()
only_seller = require_role("SELLER")

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads"))


# ---------------------------------------------------------------------------
# Helpers shared with routes_request.py
# ---------------------------------------------------------------------------

def check_pickup_date(preferred: date):
    """The preferred pickup date must be today or later, within the pickup window."""
    today = date.today()
    last = today + timedelta(days=config.PICKUP_WINDOW_DAYS)
    if not today <= preferred <= last:
        raise InvalidPickupDate(
            f"Preferred date must be between today and {config.PICKUP_WINDOW_DAYS} days from today.",
            preferred_date=str(preferred))


def listing_from_row(row) -> Listing:
    """Database row -> the validated Listing object that the ranking uses."""
    return Listing(category=row["category"], weight_kg=float(row["weight_kg"]),
                   lat=float(row["latitude"]), lon=float(row["longitude"]),
                   search_km=float(row["search_km"]), preferred_date=row["preferred_date"])


def own_listing(conn, listing_id, user):
    row = repo.get_listing(conn, listing_id)
    if not row:
        raise NotFound("Listing not found.")
    if row["seller_id"] != user["uid"]:
        raise RoleNotAllowed("This listing belongs to another seller.")
    return row


def run_search(conn, listing_row, profile, k):
    """Load dealers + weights from the database (Ananya's functions) and rank them (Engine 2)."""
    if profile not in config.WEIGHT_PROFILES:
        raise InvalidRequest(f"Unknown ranking profile: {profile}.", profile=profile)
    weights = repo.ranking_weights(profile)
    listing = listing_from_row(listing_row)
    dealers = repo.search_dealers(listing_row["category"], listing_row["category_id"],
                                  listing.lat, listing.lon, listing.search_km)
    return rank_dealers(dealers, listing, profile=profile, weights=weights, k=k)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/uploads", status_code=201)
def upload_photo(file: UploadFile = File(...), user: dict = Depends(only_seller)):
    if file.content_type not in config.ALLOWED_PHOTO_TYPES:
        raise InvalidPhotos("Only JPEG or PNG photos are allowed.", content_type=file.content_type)
    data = file.file.read(config.MAX_PHOTO_BYTES + 1)
    if len(data) > config.MAX_PHOTO_BYTES:
        raise InvalidPhotos(f"A photo must be at most {config.MAX_PHOTO_BYTES // (1024 * 1024)} MB.")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{'.png' if file.content_type == 'image/png' else '.jpg'}"
    (UPLOAD_DIR / name).write_bytes(data)
    return {"success": True, "path": f"/uploads/{name}"}


@router.post("/listings", status_code=201)
def create_listing(body: ListingIn, user: dict = Depends(only_seller)):
    # Photos: 1 to 3, and each must be a path made by our own upload route.
    if not config.MIN_PHOTOS <= len(body.photos) <= config.MAX_PHOTOS:
        raise InvalidPhotos(f"A listing needs {config.MIN_PHOTOS} to {config.MAX_PHOTOS} photos.",
                            photos=len(body.photos))
    if any(not p.startswith("/uploads/") or ".." in p for p in body.photos):
        raise InvalidPhotos("Photos must be uploaded first with POST /uploads.")

    # Rule checks (weight, search distance, pin, category name) happen in the model.
    domain = Listing(category=body.category, weight_kg=body.weight_kg, lat=body.latitude,
                     lon=body.longitude, search_km=body.search_km, preferred_date=body.preferred_date)
    check_pickup_date(body.preferred_date)

    with request_connection() as conn:
        category = repo.get_category_by_name(conn, domain.category)
        if not category or not category["is_active"]:
            raise InvalidCategory("This category is not available.", category=body.category)
        # Duplicate check: the same listing posted again within 24 hours is rejected.
        recent = [ListingRecord(r["listing_id"], r["seller_id"], r["category"], float(r["latitude"]),
                                float(r["longitude"]), float(r["weight_kg"]), r["created_at"])
                  for r in repo.recent_listings(conn, user["uid"], config.DUPLICATE_WINDOW_HOURS)]
        duplicate = find_duplicate(build_index(recent), user["uid"], domain.category, domain.lat,
                                   domain.lon, domain.weight_kg, datetime.now())
    if duplicate:
        raise DuplicateListing("You already posted a very similar listing in the last 24 hours.",
                               listing_id=duplicate.listing_id)
    # The listing and its photos are saved by Ananya's create_listing (one transaction + audit row).
    listing_id = core.create_listing(user["uid"], category["category_id"], domain.weight_kg,
                                     domain.lat, domain.lon, body.photos)
    with request_connection() as conn:
        repo.add_listing_extras(conn, listing_id, domain.search_km, domain.preferred_date, body.description)
        warnings = []
        result = clean(repo.get_listing(conn, listing_id))
        result["photos"] = repo.list_listing_photos(conn, listing_id)
        return {"success": True, "listing": result, "warnings": warnings}


@router.get("/listings")
def my_listings(user: dict = Depends(only_seller)):
    with request_connection() as conn:
        return {"success": True, "listings": clean_all(repo.list_seller_listings(conn, user["uid"]))}


@router.get("/listings/{listing_id}")
def get_listing(listing_id: int, user: dict = Depends(only_seller)):
    with request_connection() as conn:
        row = own_listing(conn, listing_id, user)
        body = clean(row)
        body["photos"] = repo.list_listing_photos(conn, listing_id)
        body["requests"] = clean_all(repo.list_listing_requests(conn, listing_id))
        return {"success": True, "listing": body}


@router.get("/listings/{listing_id}/dealers")
def search_dealers(listing_id: int, profile: str = config.DEFAULT_PROFILE, k: int = config.TOP_K,
                   user: dict = Depends(only_seller)):
    with request_connection() as conn:
        row = own_listing(conn, listing_id, user)
        result = run_search(conn, row, profile, k)
        body = result.to_dict()
        names = repo.get_dealer_names(conn, [r["dealer_id"] for r in body["results"]])
        for item in body["results"]:
            item["business_name"] = names.get(item["dealer_id"])
        return {"success": True, "listing_id": listing_id, **body}
