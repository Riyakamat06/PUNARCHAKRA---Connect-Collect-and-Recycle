"""
schemas.py  -  the shape of the data the API accepts (Engine 3).

FastAPI checks every request body against these classes BEFORE a route runs, so
a missing field or a text where a number belongs is refused with the standard
error (code VALIDATION_ERROR, HTTP 400).

Rule-level checks (weight above 1000 kg, search distance 1 to 50 km, rating
1 to 5 ...) are NOT done here. They are done by the Logic engine, which answers
with a named error code (INVALID_WEIGHT, INVALID_RADIUS ...), as in the Gate 2
interface contract.
"""

from datetime import date, time
from typing import List, Literal, Optional

from pydantic import BaseModel


class RegisterIn(BaseModel):
    name: str
    email: str
    password: str
    role: Literal["SELLER", "DEALER"]       # administrators are created by a script
    phone: Optional[str] = None


class LoginIn(BaseModel):
    email: str
    password: str


class DealerProfileIn(BaseModel):
    business_name: str
    latitude: float
    longitude: float
    service_radius_km: float
    capacity_kg: float
    open_days: List[int]                    # 0 = Monday ... 6 = Sunday


class DealerProfilePatch(BaseModel):
    business_name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    service_radius_km: Optional[float] = None
    capacity_kg: Optional[float] = None
    open_days: Optional[List[int]] = None


class RateIn(BaseModel):
    category: str
    rate_per_kg: float


class ListingIn(BaseModel):
    category: str
    weight_kg: float
    latitude: float
    longitude: float
    search_km: float
    preferred_date: date
    description: Optional[str] = None
    photos: List[str]                        # paths returned by POST /uploads


class RequestsIn(BaseModel):
    profile: str = "best_price"
    dealer_ids: List[int]
    window_start: time
    window_end: time


class CounterIn(BaseModel):
    counter_rate: float
    note: Optional[str] = None


class MessageIn(BaseModel):
    body: str


class PaymentIn(BaseModel):
    method: Literal["CASH", "UPI", "BANK_TRANSFER"] = "CASH"
    reference: Optional[str] = None


class NoteIn(BaseModel):
    note: Optional[str] = None


class PickupIn(BaseModel):
    actual_kg: float


class WeightResponseIn(BaseModel):
    response: Literal["AGREE", "DISAGREE"]


class RatingIn(BaseModel):
    stars: int
    review: Optional[str] = None


class DecisionIn(BaseModel):
    decision: Literal["APPROVE_DEALER_WEIGHT", "CANCEL_PICKUP"]
    note: Optional[str] = None


class WeightsIn(BaseModel):
    price: float
    availability: float
    reliability: float
    distance: float


class CategoryActiveIn(BaseModel):
    is_active: bool
