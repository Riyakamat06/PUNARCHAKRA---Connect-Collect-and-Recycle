"""
test_api_rules.py - Engine 4 (Testing)

What this file checks: input rules and access rules of the real API on a real MySQL database.
- Role format: register accepts SELLER or DEALER only, in capital letters (NFR-04, cheat sheet).
- /auth/me returns the user, and the dealer profile only for a dealer.
- Weight above 0 and at most 1,000 kg; search distance 1 to 50 km (AC-02, LG-04, LG-05).
- Photos: JPG or PNG, up to 5 MB, 1 to 3 per listing (NFR-09).
- A role cannot call another role's API (AC-01, NFR-04).
- Payment method is CASH, UPI or BANK_TRANSFER; a reference is needed unless CASH (FR-20, AC-13).
Expected results come from Gate 1 and the synopsis. Wrong input must give 400 (error contract IC-03).
These tests need a real MySQL 8.0.16 or later. Without it they are skipped, not failed.
"""

# pytest gives parametrize.
import pytest

# The map pin of the seller and the helpers shared with the other API tests.
from .factories import BASE_LAT, BASE_LON
# Helpers: register, make a dealer, make a listing, send requests, post, tomorrow's date, a tiny PNG.
from .api_helpers import TINY_PNG, ask, auth, make_dealer, make_listing, post, register, tomorrow, upload_photo


def listing_body(photos, weight=100, search_km=10):
    """A listing request body with the given photo paths."""
    # Return the body in the field names of the cheat sheet.
    return {"category": "metal", "weight_kg": weight, "latitude": BASE_LAT, "longitude": BASE_LON,
            "search_km": search_km, "preferred_date": str(tomorrow()), "photos": photos}


# ---- role format and /auth/me -----------------------------------------------------

@pytest.mark.parametrize("role", ["seller", "dealer", "Seller", "ADMIN", "", "BUYER"])
def test_register_refuses_a_role_that_is_not_SELLER_or_DEALER(client, role):
    """Only SELLER and DEALER in capital letters can register."""
    # Try to register with the given role.
    r = client.post("/auth/register", json={"name": "x", "email": "x@t.in", "password": "password123", "role": role})
    # It is refused as wrong input.
    assert r.status_code == 400, r.text


def test_auth_me_returns_the_user_and_the_dealer_only_for_a_dealer(client):
    """/auth/me: seller has no dealer profile; a dealer with a profile has one."""
    # A seller.
    seller = register(client, "SELLER", "s@t.in")
    # A dealer with a profile.
    dealer, dealer_id = make_dealer(client, "d@t.in")
    # The seller's answer.
    me_s = client.get("/auth/me", headers=seller).json()
    # Role is in capital letters and there is no dealer.
    assert me_s["success"] and me_s["user"]["role"] == "SELLER" and me_s["dealer"] is None
    # The dealer's answer.
    me_d = client.get("/auth/me", headers=dealer).json()
    # Role DEALER and the dealer profile is there.
    assert me_d["user"]["role"] == "DEALER" and me_d["dealer"]["dealer_id"] == dealer_id
    # Without a token the call is refused.
    assert client.get("/auth/me").status_code == 401


# ---- listing limits --------------------------------------------------------------

@pytest.mark.parametrize("weight,expected", [(0, 400), (-5, 400), (1000, 201), (1001, 400)])
def test_listing_weight_limits(client, weight, expected):
    """Weight must be above 0 and at most 1,000 kg."""
    # A seller with one uploaded photo.
    seller = register(client, "SELLER", "s@t.in")
    # Create the listing with the given weight.
    r = client.post("/listings", headers=seller, json=listing_body([upload_photo(client, seller)], weight=weight))
    # The expected status.
    assert r.status_code == expected, r.text


@pytest.mark.parametrize("km,expected", [(0, 400), (1, 201), (50, 201), (51, 400)])
def test_listing_search_distance_limits(client, km, expected):
    """Search distance must be 1 to 50 km."""
    # A seller with one uploaded photo.
    seller = register(client, "SELLER", "s@t.in")
    # Create the listing with the given distance.
    r = client.post("/listings", headers=seller, json=listing_body([upload_photo(client, seller)], search_km=km))
    # The expected status.
    assert r.status_code == expected, r.text


# ---- photos ----------------------------------------------------------------------

def test_listing_needs_1_to_3_photos(client):
    """0 photos and 4 photos are refused; 1 and 3 photos are accepted."""
    # A seller.
    seller = register(client, "SELLER", "s@t.in")
    # Upload 4 photos.
    paths = [upload_photo(client, seller) for _ in range(4)]
    # Zero photos is refused.
    assert client.post("/listings", headers=seller, json=listing_body([])).status_code == 400
    # Four photos is refused.
    assert client.post("/listings", headers=seller, json=listing_body(paths)).status_code == 400
    # One photo is accepted.
    assert client.post("/listings", headers=seller, json=listing_body(paths[:1])).status_code == 201
    # Three photos are accepted (different weight so it is not a duplicate listing).
    assert client.post("/listings", headers=seller, json=listing_body(paths[:3], weight=200)).status_code == 201


def test_upload_accepts_png_and_jpeg_and_refuses_other_types(client):
    """JPG and PNG are accepted; GIF and PDF are refused."""
    # A seller.
    seller = register(client, "SELLER", "s@t.in")
    # A PNG is accepted.
    assert client.post("/uploads", headers=seller, files={"file": ("a.png", TINY_PNG, "image/png")}).status_code == 201
    # A JPEG content type is accepted (content of a tiny file is enough for the type check).
    assert client.post("/uploads", headers=seller, files={"file": ("a.jpg", TINY_PNG, "image/jpeg")}).status_code == 201
    # A GIF is refused.
    assert client.post("/uploads", headers=seller, files={"file": ("a.gif", b"GIF89a", "image/gif")}).status_code == 400
    # A PDF is refused.
    assert client.post("/uploads", headers=seller, files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}).status_code == 400


def test_a_3_mb_png_is_accepted_because_the_limit_is_5_mb(client):
    """NFR-09: a photo up to 5 MB is accepted."""
    # A seller.
    seller = register(client, "SELLER", "s@t.in")
    # A PNG that is 3 MB (the tiny PNG plus padding).
    big = TINY_PNG + b"0" * (3 * 1024 * 1024)
    # It is accepted.
    assert client.post("/uploads", headers=seller, files={"file": ("big.png", big, "image/png")}).status_code == 201


def test_a_6_mb_png_is_refused(client):
    """NFR-09: a photo above 5 MB is refused with a message."""
    # A seller.
    seller = register(client, "SELLER", "s@t.in")
    # A PNG that is 6 MB.
    big = TINY_PNG + b"0" * (6 * 1024 * 1024)
    # It is refused.
    assert client.post("/uploads", headers=seller, files={"file": ("big.png", big, "image/png")}).status_code == 400


# ---- wrong role -------------------------------------------------------------------

def test_every_role_is_refused_on_the_other_roles_calls(client):
    """AC-01 and NFR-04: the wrong role gets 403 and nothing changes."""
    # A seller and a dealer.
    seller = register(client, "SELLER", "s@t.in")
    # The dealer account.
    dealer, _ = make_dealer(client, "d@t.in")
    # The seller calls an administrator API.
    assert client.get("/admin/audit", headers=seller).status_code == 403
    # The seller calls a dealer API.
    assert client.get("/dealer/requests", headers=seller).status_code == 403
    # The dealer calls an administrator API.
    assert client.get("/admin/audit", headers=dealer).status_code == 403
    # The dealer calls a seller API (create a listing).
    assert client.post("/listings", headers=dealer, json=listing_body(["/uploads/x.png"])).status_code == 403
    # Nobody logged in is refused (401).
    assert client.get("/admin/audit").status_code == 401


# ---- payment method and reference ---------------------------------------------------

def picked_and_agreed(client):
    """A request that is Picked Up (96 of 100 kg) and agreed by the seller. Returns the dealer and the id."""
    # A seller, a dealer, a listing and a request.
    seller = register(client, "SELLER", "s@t.in")
    # The dealer.
    dealer, dealer_id = make_dealer(client, "d@t.in", rate=30.0)
    # The listing.
    listing_id, _ = make_listing(client, seller, weight=100)
    # The request.
    rid = ask(client, seller, listing_id, [dealer_id])[0]
    # Accept, pick up 96 kg, seller agrees.
    post(client, dealer, f"/requests/{rid}/accept")
    # The pickup.
    post(client, dealer, f"/requests/{rid}/pickup", actual_kg=96)
    # The seller agrees.
    post(client, seller, f"/requests/{rid}/weight-response", response="AGREE")
    # Give back what the tests need.
    return dealer, rid


@pytest.mark.parametrize("body", [{"method": "CHEQUE", "reference": "R1"}, {"method": "UPI"},
                                  {"method": "BANK_TRANSFER"}, {"method": "UPI", "reference": ""}])
def test_payment_refuses_an_unknown_method_and_a_missing_reference(client, body):
    """Cheque is not allowed; UPI and bank transfer need a reference."""
    # A request ready for payment.
    dealer, rid = picked_and_agreed(client)
    # Try to record the payment.
    r = post(client, dealer, f"/requests/{rid}/payment", **body)
    # It is refused as wrong input.
    assert r.status_code == 400, r.text


def test_payment_by_upi_with_a_reference_stores_96_kg_x_30(client):
    """AC-13: 96 kg x 30 per kg = 2,880 with the method and the reference."""
    # A request ready for payment.
    dealer, rid = picked_and_agreed(client)
    # Record the payment by UPI with a reference.
    paid = post(client, dealer, f"/requests/{rid}/payment", method="UPI", reference="UPI987").json()["request"]
    # Hand calculation: 96 x 30 = 2,880.
    assert paid["payment"]["amount"] == 2880.0 and paid["payment"]["reference"] == "UPI987"
