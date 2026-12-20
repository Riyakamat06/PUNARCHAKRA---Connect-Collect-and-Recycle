"""Repository functions (Engine 1). Each public function is ONE database transaction:
it either fully happens or does not happen at all, and writes an audit_log row.

The database is the final guard. Even if a function is called wrongly, the triggers,
CHECKs and UNIQUE indexes refuse illegal changes and you get a DatabaseRuleError.
The Python checks here only stop "wrong person" mistakes early with a clear error.

Money is Decimal (never float). Ranking numbers (distance, price used for scoring)
are returned as float so Engine 2 can calculate with them directly.
"""
import math
from datetime import date, time
from decimal import ROUND_HALF_UP, Decimal

from .connection import get_connection, transaction
from .errors import DatabaseRuleError, NotAllowedError, NotFoundError

WEEKDAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
PROFILES = ("BEST_PRICE", "NEAREST_TRUSTED")


# ----------------------------------------------------------------- helpers
def _money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def write_audit(cur, actor_id, action, entity_type, entity_id, details=None):
    """Append one row to audit_log. Pass the cursor of the running transaction."""
    cur.execute(
        "INSERT INTO audit_log (actor_id, action, entity_type, entity_id, details) "
        "VALUES (%s, %s, %s, %s, %s)",
        (actor_id, action, entity_type, entity_id, details),
    )


def _load_request(cur, request_id):
    cur.execute(
        "SELECT r.request_id, r.listing_id, r.dealer_id, r.status, r.price_at_request, "
        "       r.counter_price_per_kg, r.agreed_price_per_kg, "
        "       l.seller_id, l.status AS listing_status, l.est_weight_kg, "
        "       d.user_id AS dealer_user_id "
        "FROM requests r "
        "JOIN listings l ON l.listing_id = r.listing_id "
        "JOIN dealers  d ON d.dealer_id  = r.dealer_id "
        "WHERE r.request_id = %s",
        (request_id,),
    )
    row = cur.fetchone()
    if row is None:
        raise NotFoundError(f"Request {request_id} not found")
    return row


def _user_role(cur, user_id):
    cur.execute("SELECT role FROM users WHERE user_id = %s", (user_id,))
    row = cur.fetchone()
    return row["role"] if row else None


def _require(condition, message):
    if not condition:
        raise NotAllowedError(message)


def _require_party(cur, req, user_id):
    """Only the seller, the dealer or an admin of this request may read it."""
    _require(user_id in (req["seller_id"], req["dealer_user_id"]) or _user_role(cur, user_id) == "ADMIN",
             "Only the seller, the dealer or an admin can view this request")


def _reopen_listing_if_held(cur, req):
    """After a cancelled ACCEPTED / PICKED_UP request, free the listing again."""
    if req["status"] in ("ACCEPTED", "PICKED_UP") and req["listing_status"] == "ACCEPTED":
        cur.execute("UPDATE listings SET status = 'OPEN' WHERE listing_id = %s", (req["listing_id"],))


# ------------------------------------------------------- listings & search
def create_listing(seller_id, category_id, est_weight_kg, latitude, longitude,
                   photo_paths, dup_key=None):
    """Create a listing with 1 to 3 photos in one transaction. Returns listing_id."""
    if not 1 <= len(photo_paths) <= 3:
        raise DatabaseRuleError("A listing needs 1 to 3 photos")
    with transaction() as cur:
        cur.execute(
            "INSERT INTO listings (seller_id, category_id, est_weight_kg, latitude, longitude, dup_key) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (seller_id, category_id, _money(est_weight_kg), latitude, longitude, dup_key),
        )
        listing_id = cur.lastrowid
        for order, path in enumerate(photo_paths, start=1):
            cur.execute(
                "INSERT INTO listing_photos (listing_id, photo_path, sort_order) VALUES (%s, %s, %s)",
                (listing_id, path, order),
            )
        write_audit(cur, seller_id, "LISTING_CREATED", "LISTING", listing_id)
    return listing_id


def build_candidates_query(category_id, seller_lat, seller_lon, max_distance_km, ignore_indexes=False):
    """Returns (sql, params) of the candidate search. Kept separate so the benchmark script
    can EXPLAIN and time exactly the query the app runs. ignore_indexes=True adds
    IGNORE INDEX hints for our search indexes (ONLY used by the benchmark, never by the app)."""
    d_lat = max_distance_km / 111.0
    d_lon = max_distance_km / (111.0 * max(math.cos(math.radians(seller_lat)), 0.01))
    hint_d = "IGNORE INDEX (idx_dealers_lat_lon) " if ignore_indexes else ""
    hint_m = "IGNORE INDEX (idx_dm_category_dealer) " if ignore_indexes else ""
    hint_r = "IGNORE INDEX (idx_rates_cat_price) " if ignore_indexes else ""
    sql = (
        "SELECT d.dealer_id, d.business_name, d.latitude, d.longitude, d.service_radius_km, "
        "       d.daily_capacity_kg, d.available_days, d.is_verified, r.price_per_kg, "
        "       ROUND(ST_Distance_Sphere(POINT(d.longitude, d.latitude), POINT(%s, %s)) / 1000, 3) AS distance_km, "
        "       COALESCE(st.paid_count, 0)     AS completed_pickups, "
        "       COALESCE(st.accepted_count, 0) AS accepted_requests, "
        "       COALESCE(rt.rating_count, 0)   AS rating_count, "
        "       rt.avg_rating "
        f"FROM dealers d {hint_d}"
        f"JOIN dealer_materials m {hint_m}ON m.dealer_id = d.dealer_id AND m.category_id = %s "
        f"JOIN dealer_rates     r {hint_r}ON r.dealer_id = d.dealer_id AND r.category_id = %s "
        "LEFT JOIN (SELECT dealer_id, SUM(status = 'PAID') AS paid_count, "
        "                  SUM(status IN ('ACCEPTED','PICKED_UP','PAID') OR COALESCE(cancelled_from, '') IN ('ACCEPTED','PICKED_UP')) AS accepted_count "
        "           FROM requests GROUP BY dealer_id) st ON st.dealer_id = d.dealer_id "
        "LEFT JOIN (SELECT dealer_id, COUNT(*) AS rating_count, AVG(stars) AS avg_rating "
        "           FROM ratings GROUP BY dealer_id) rt ON rt.dealer_id = d.dealer_id "
        "WHERE d.is_active = TRUE "
        "  AND d.latitude  BETWEEN %s AND %s "
        "  AND d.longitude BETWEEN %s AND %s "
        "ORDER BY d.dealer_id"
    )
    params = (seller_lon, seller_lat, category_id, category_id,
              seller_lat - d_lat, seller_lat + d_lat, seller_lon - d_lon, seller_lon + d_lon)
    return sql, params


def fetch_candidates(category_id, seller_lat, seller_lon, max_distance_km):
    """Raw candidate dealers for Engine 2 (ranking). A square 'bounding box' around the
    seller is used so the (latitude, longitude) index can be used.

    It returns active dealers that accept the category and have a rate, INSIDE the box.
    It does NOT apply the hard filters (exact distance, service radius, capacity,
    e-waste verification, availability): those belong to Engine 2, so there is one copy.

    Each dealer is a dict:
        dealer_id, business_name, latitude, longitude, service_radius_km (float),
        daily_capacity_kg (float), available_days (list like ['MON','TUE']),
        is_verified (bool), price_per_kg (float), distance_km (float),
        completed_pickups (int, status PAID), accepted_requests (int: requests that were accepted,
        incl. ones cancelled after acceptance; completion rate = completed_pickups / accepted_requests),
        rating_count (int), avg_rating (float or None)
    """
    sql, params = build_candidates_query(category_id, seller_lat, seller_lon, max_distance_km)
    with transaction() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    result = []
    for r in rows:
        days = r["available_days"]
        days = days if isinstance(days, (set, frozenset, list, tuple)) else str(days).split(",")
        result.append({
            "dealer_id": r["dealer_id"],
            "business_name": r["business_name"],
            "latitude": float(r["latitude"]),
            "longitude": float(r["longitude"]),
            "service_radius_km": float(r["service_radius_km"]),
            "daily_capacity_kg": float(r["daily_capacity_kg"]),
            "available_days": sorted(days, key=WEEKDAYS.index),
            "is_verified": bool(r["is_verified"]),
            "price_per_kg": float(r["price_per_kg"]),
            "distance_km": float(r["distance_km"]),
            "completed_pickups": int(r["completed_pickups"]),
            "accepted_requests": int(r["accepted_requests"]),
            "rating_count": int(r["rating_count"]),
            "avg_rating": None if r["avg_rating"] is None else float(r["avg_rating"]),
        })
    return result


def get_ranking_weights(profile_name):
    """Weights of one profile, e.g. {'price': 0.4, 'availability': 0.25, ...}.
    Raises DatabaseRuleError if the four weights do not add up to 1."""
    if profile_name not in PROFILES:
        raise DatabaseRuleError(f"Unknown ranking profile: {profile_name}")
    with transaction() as cur:
        cur.execute("SELECT factor_name, weight FROM ranking_weights WHERE profile_name = %s", (profile_name,))
        rows = cur.fetchall()
    weights = {r["factor_name"]: Decimal(r["weight"]) for r in rows}
    if set(weights) != {"price", "availability", "reliability", "distance"}:
        raise DatabaseRuleError(f"Profile {profile_name} must have exactly the 4 factors")
    if sum(weights.values()) != Decimal("1"):
        raise DatabaseRuleError(f"Weights of {profile_name} add up to {sum(weights.values())}, not 1")
    return {k: float(v) for k, v in weights.items()}


# ---------------------------------------------------------------- requests
def create_request(seller_id, listing_id, dealer_id, preferred_date, window_start, window_end,
                   ranking_profile=None, rank_position=None, score_snapshot=None):
    """Seller sends a request to one dealer. The dealer's current rate for the listing's
    category is saved as price_at_request. Returns request_id. Call it once per dealer."""
    with transaction() as cur:
        cur.execute("SELECT seller_id, category_id FROM listings WHERE listing_id = %s", (listing_id,))
        listing = cur.fetchone()
        if listing is None:
            raise NotFoundError(f"Listing {listing_id} not found")
        _require(listing["seller_id"] == seller_id, "Only the listing's seller can send requests")
        cur.execute("SELECT price_per_kg FROM dealer_rates WHERE dealer_id = %s AND category_id = %s",
                    (dealer_id, listing["category_id"]))
        rate = cur.fetchone()
        if rate is None:
            raise DatabaseRuleError("Request refused: dealer does not accept this material")
        cur.execute(
            "INSERT INTO requests (listing_id, dealer_id, price_at_request, preferred_date, "
            "window_start, window_end, ranking_profile, rank_position, score_snapshot) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (listing_id, dealer_id, rate["price_per_kg"], preferred_date, window_start, window_end,
             ranking_profile, rank_position, score_snapshot),
        )
        request_id = cur.lastrowid
        write_audit(cur, seller_id, "REQUEST_SENT", "REQUEST", request_id, f"dealer {dealer_id}")
    return request_id


def dealer_reject(request_id, dealer_user_id):
    with transaction() as cur:
        req = _load_request(cur, request_id)
        _require(req["dealer_user_id"] == dealer_user_id, "Only the requested dealer can reject")
        cur.execute("UPDATE requests SET status = 'REJECTED' WHERE request_id = %s", (request_id,))
        write_audit(cur, dealer_user_id, "REQUEST_REJECTED", "REQUEST", request_id)


def dealer_counter(request_id, dealer_user_id, price, note=None):
    """The ONE counter-offer. Also posts a COUNTER message (price + optional note) in the
    same transaction, so the chat shows it. A second counter is refused by the database."""
    price = _money(price)
    with transaction() as cur:
        req = _load_request(cur, request_id)
        _require(req["dealer_user_id"] == dealer_user_id, "Only the requested dealer can counter")
        cur.execute("UPDATE requests SET status = 'COUNTER_OFFER', counter_price_per_kg = %s WHERE request_id = %s",
                    (price, request_id))
        cur.execute("INSERT INTO request_messages (request_id, sender_id, kind, body, amount_per_kg) "
                    "VALUES (%s, %s, 'COUNTER', %s, %s)", (request_id, dealer_user_id, note, price))
        write_audit(cur, dealer_user_id, "COUNTER_OFFER", "REQUEST", request_id, str(price))


def seller_reject_counter(request_id, seller_id):
    with transaction() as cur:
        req = _load_request(cur, request_id)
        _require(req["seller_id"] == seller_id, "Only the seller can answer a counter-offer")
        _require(req["status"] == "COUNTER_OFFER", "There is no counter-offer to reject")
        cur.execute("UPDATE requests SET status = 'REJECTED' WHERE request_id = %s", (request_id,))
        write_audit(cur, seller_id, "COUNTER_REJECTED", "REQUEST", request_id)


def accept_request(request_id, actor_user_id):
    """Dealer accepts a new request, or seller accepts a counter-offer. Uses the stored
    procedure sp_accept_request, which locks the rows so two accepts for one listing
    cannot both succeed. Returns the agreed price (Decimal)."""
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.callproc("sp_accept_request", (request_id, actor_user_id))
        cur.execute("SELECT agreed_price_per_kg FROM requests WHERE request_id = %s", (request_id,))
        row = cur.fetchone()
        return Decimal(row["agreed_price_per_kg"])
    except Exception as err:
        import mysql.connector
        if isinstance(err, mysql.connector.Error):
            raise DatabaseRuleError(err.msg, err.errno) from err
        raise
    finally:
        cur.close()
        conn.close()


def cancel_request(request_id, actor_id, note=None):
    """Seller withdraws, or dealer / admin cancels. (There is no WITHDRAWN status.)
    BR-15: once the status is PICKED_UP, only an ADMIN may cancel. The note and the
    status it was cancelled from are stored. An accepted request reopens the listing."""
    with transaction() as cur:
        req = _load_request(cur, request_id)
        is_admin = _user_role(cur, actor_id) == "ADMIN"
        _require(is_admin or actor_id in (req["seller_id"], req["dealer_user_id"]),
                 "Only the seller, the dealer or an admin can cancel")
        _require(is_admin or req["status"] != "PICKED_UP", "Once picked up, only an admin can cancel")
        cur.execute("UPDATE requests SET status = 'CANCELLED', cancel_note = %s, cancelled_from = %s "
                    "WHERE request_id = %s", (note, req["status"], request_id))
        _reopen_listing_if_held(cur, req)
        write_audit(cur, actor_id, "REQUEST_CANCELLED", "REQUEST", request_id, note)


# ------------------------------------------------- pickup, weight, payment
def mark_picked_up(request_id, dealer_user_id):
    with transaction() as cur:
        req = _load_request(cur, request_id)
        _require(req["dealer_user_id"] == dealer_user_id, "Only the dealer can mark the pickup")
        cur.execute("UPDATE requests SET status = 'PICKED_UP' WHERE request_id = %s", (request_id,))
        write_audit(cur, dealer_user_id, "PICKED_UP", "REQUEST", request_id)


def record_weight(request_id, dealer_user_id, actual_weight_kg):
    """Dealer enters the actual weight. The estimated weight is taken from the listing.
    Returns {'difference_pct': float, 'needs_review': bool}. The 10% rule lives in the database."""
    with transaction() as cur:
        req = _load_request(cur, request_id)
        _require(req["dealer_user_id"] == dealer_user_id, "Only the dealer can record the weight")
        cur.execute(
            "INSERT INTO weight_records (request_id, estimated_weight_kg, actual_weight_kg) VALUES (%s, %s, %s)",
            (request_id, req["est_weight_kg"], _money(actual_weight_kg)),
        )
        cur.execute("SELECT difference_pct, needs_review FROM weight_records WHERE request_id = %s", (request_id,))
        w = cur.fetchone()
        write_audit(cur, dealer_user_id, "WEIGHT_RECORDED", "REQUEST", request_id, f"{_money(actual_weight_kg)} kg")
    return {"difference_pct": float(w["difference_pct"]), "needs_review": bool(w["needs_review"])}


def seller_confirm_weight(request_id, seller_id, agree):
    """Seller answers Agree (True) or Disagree (False). Returns {'needs_review': bool}."""
    with transaction() as cur:
        req = _load_request(cur, request_id)
        _require(req["seller_id"] == seller_id, "Only the seller can confirm the weight")
        cur.execute("UPDATE weight_records SET seller_decision = %s WHERE request_id = %s",
                    ("AGREE" if agree else "DISAGREE", request_id))
        if cur.rowcount == 0:
            raise NotFoundError("No weight has been recorded for this request yet")
        cur.execute("SELECT needs_review FROM weight_records WHERE request_id = %s", (request_id,))
        w = cur.fetchone()
        write_audit(cur, seller_id, "WEIGHT_AGREED" if agree else "WEIGHT_DISAGREED", "REQUEST", request_id)
    return {"needs_review": bool(w["needs_review"])}


def admin_review_weight(request_id, admin_id, decision, note):
    """Admin decides a mismatch: decision 'APPROVED' (dealer's weight stands) or
    'CANCELLED' (pickup cancelled, listing reopened). A note is required."""
    with transaction() as cur:
        req = _load_request(cur, request_id)
        cur.execute("SELECT weight_id FROM weight_records WHERE request_id = %s", (request_id,))
        w = cur.fetchone()
        if w is None:
            raise NotFoundError("No weight has been recorded for this request yet")
        cur.execute(
            "INSERT INTO mismatch_reviews (weight_id, reviewed_by, decision, note) VALUES (%s, %s, %s, %s)",
            (w["weight_id"], admin_id, decision, note),
        )
        if decision == "CANCELLED":
            cur.execute("UPDATE requests SET status = 'CANCELLED', cancel_note = %s, cancelled_from = %s "
                        "WHERE request_id = %s", (note, req["status"], request_id))
            _reopen_listing_if_held(cur, req)
        write_audit(cur, admin_id, f"WEIGHT_REVIEW_{decision}", "REQUEST", request_id, note)


def record_payment(request_id, recorded_by, method="CASH", reference=None):
    """Record the payment: amount = actual weight x agreed rate (worked out here, checked
    again by the database). method is CASH, UPI or BANK_TRANSFER; a reference is required
    unless CASH. Marks the request PAID and the listing COMPLETED. Returns payment_id."""
    with transaction() as cur:
        req = _load_request(cur, request_id)
        _require(recorded_by == req["dealer_user_id"] or _user_role(cur, recorded_by) == "ADMIN",
                 "Only the dealer or an admin can record the payment")
        cur.execute("SELECT actual_weight_kg FROM weight_records WHERE request_id = %s", (request_id,))
        w = cur.fetchone()
        if w is None or req["agreed_price_per_kg"] is None:
            raise DatabaseRuleError("Payment refused: no recorded weight or no agreed price")
        amount = _money(Decimal(w["actual_weight_kg"]) * Decimal(req["agreed_price_per_kg"]))
        cur.execute("INSERT INTO payments (request_id, amount, method, reference, recorded_by) "
                    "VALUES (%s, %s, %s, %s, %s)", (request_id, amount, method, reference, recorded_by))
        payment_id = cur.lastrowid
        cur.execute("UPDATE requests SET status = 'PAID' WHERE request_id = %s", (request_id,))
        cur.execute("UPDATE listings SET status = 'COMPLETED' WHERE listing_id = %s", (req["listing_id"],))
        write_audit(cur, recorded_by, "PAYMENT_RECORDED", "REQUEST", request_id, f"{amount} {method}")
    return payment_id


def add_rating(request_id, seller_id, stars, review_text=None):
    """Seller rates the dealer after the request is PAID."""
    with transaction() as cur:
        req = _load_request(cur, request_id)
        _require(req["seller_id"] == seller_id, "Only the seller can rate")
        cur.execute(
            "INSERT INTO ratings (request_id, dealer_id, seller_id, stars, review_text) VALUES (%s, %s, %s, %s, %s)",
            (request_id, req["dealer_id"], seller_id, stars, review_text),
        )
        write_audit(cur, seller_id, "RATING_ADDED", "REQUEST", request_id, f"{stars} stars")


# ------------------------------------------------------- chat and timeline
def add_message(request_id, sender_id, body):
    """Post a TEXT message in the request's chat. Only the seller or the dealer of the
    request may post, and not after REJECTED / CANCELLED (database trigger). Returns message_id."""
    with transaction() as cur:
        _load_request(cur, request_id)
        cur.execute("INSERT INTO request_messages (request_id, sender_id, kind, body) VALUES (%s, %s, 'TEXT', %s)",
                    (request_id, sender_id, body))
        message_id = cur.lastrowid
        write_audit(cur, sender_id, "MESSAGE_SENT", "REQUEST", request_id)
    return message_id


def list_messages(request_id, user_id):
    """Chat of a request, oldest first. Keys: message_id, sender_id, sender_name, sender_role,
    kind, body, amount_per_kg (Decimal or None), created_at. Seller, dealer or admin only."""
    with transaction() as cur:
        _require_party(cur, _load_request(cur, request_id), user_id)
        cur.execute(
            "SELECT m.message_id, m.sender_id, u.name AS sender_name, u.role AS sender_role, m.kind, "
            "       m.body, m.amount_per_kg, m.created_at "
            "FROM request_messages m JOIN users u ON u.user_id = m.sender_id "
            "WHERE m.request_id = %s ORDER BY m.created_at, m.message_id", (request_id,))
        return cur.fetchall()


def get_timeline(request_id, user_id):
    """Status history of a request, read from audit_log. Keys: log_id, action, actor_id,
    actor_name, details, created_at. Seller, dealer or admin only."""
    with transaction() as cur:
        _require_party(cur, _load_request(cur, request_id), user_id)
        cur.execute(
            "SELECT a.log_id, a.action, a.actor_id, u.name AS actor_name, a.details, a.created_at "
            "FROM audit_log a JOIN users u ON u.user_id = a.actor_id "
            "WHERE a.entity_type = 'REQUEST' AND a.entity_id = %s ORDER BY a.created_at, a.log_id", (request_id,))
        return cur.fetchall()


# ------------------------------------------------- users and dealer profiles
def create_user(name, email, phone, password_hash, role, allow_admin=False):
    """Register a real user. The caller must pass a password HASH (never the password).
    role is SELLER or DEALER; ADMIN only with allow_admin=True (never from the public
    register endpoint). The email is trimmed and compared without case. Returns user_id."""
    email = (email or "").strip().lower()
    if not email or not name or not password_hash:
        raise DatabaseRuleError("name, email and password_hash are required")
    if role not in ("SELLER", "DEALER") and not (role == "ADMIN" and allow_admin):
        raise DatabaseRuleError("Registration role must be SELLER or DEALER")
    with transaction() as cur:
        cur.execute("SELECT 1 FROM users WHERE email = %s", (email,))
        if cur.fetchone():
            raise DatabaseRuleError("Email already registered")
        cur.execute("INSERT INTO users (name, email, phone, password_hash, role) VALUES (%s, %s, %s, %s, %s)",
                    (name.strip(), email, phone, password_hash, role))
        user_id = cur.lastrowid
        write_audit(cur, user_id, "USER_REGISTERED", "USER", user_id, role)
    return user_id


def get_user_by_email(email):
    """For login. Returns {user_id, name, email, phone, password_hash, role, is_active} or None.
    The caller checks the password hash and is_active. Never send password_hash to the browser."""
    with transaction() as cur:
        cur.execute("SELECT user_id, name, email, phone, password_hash, role, is_active "
                    "FROM users WHERE email = %s", ((email or "").strip().lower(),))
        return cur.fetchone()


def get_user(user_id):
    """Safe profile (no password hash): {user_id, name, email, phone, role, is_active, created_at}."""
    with transaction() as cur:
        cur.execute("SELECT user_id, name, email, phone, role, is_active, created_at FROM users WHERE user_id = %s",
                    (user_id,))
        row = cur.fetchone()
    if row is None:
        raise NotFoundError(f"User {user_id} not found")
    return row


def create_dealer_profile(user_id, business_name, latitude, longitude, service_radius_km,
                          daily_capacity_kg, materials, available_days=None):
    """Create the dealer profile of a DEALER user in one transaction: the dealer row, the
    materials accepted and a price per kg for each. materials = {category_id: price_per_kg}.
    available_days = list like ['MON','WED'] (default: all week). A new dealer is NOT verified.
    Returns dealer_id."""
    if not materials:
        raise DatabaseRuleError("A dealer must accept at least one material")
    days = list(WEEKDAYS) if available_days is None else list(available_days)
    if not days or any(d not in WEEKDAYS for d in days):
        raise DatabaseRuleError("available_days must be a non-empty list of MON..SUN")
    with transaction() as cur:
        cur.execute(
            "INSERT INTO dealers (user_id, business_name, latitude, longitude, service_radius_km, "
            "daily_capacity_kg, available_days) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (user_id, business_name, latitude, longitude, service_radius_km, daily_capacity_kg,
             ",".join(sorted(set(days), key=WEEKDAYS.index))))
        dealer_id = cur.lastrowid
        for category_id, price in materials.items():
            cur.execute("INSERT INTO dealer_materials (dealer_id, category_id) VALUES (%s, %s)", (dealer_id, category_id))
            cur.execute("INSERT INTO dealer_rates (dealer_id, category_id, price_per_kg) VALUES (%s, %s, %s)",
                        (dealer_id, category_id, _money(price)))
        write_audit(cur, user_id, "DEALER_PROFILE_CREATED", "DEALER", dealer_id)
    return dealer_id


def verify_dealer(dealer_id, admin_id):
    """Admin verifies a dealer (needed for e-waste). A non-admin is refused by the database."""
    with transaction() as cur:
        cur.execute("SELECT 1 FROM dealers WHERE dealer_id = %s", (dealer_id,))
        if cur.fetchone() is None:
            raise NotFoundError(f"Dealer {dealer_id} not found")
        cur.execute("UPDATE dealers SET is_verified = TRUE, verified_by = %s, verified_at = NOW() "
                    "WHERE dealer_id = %s", (admin_id, dealer_id))
        write_audit(cur, admin_id, "DEALER_VERIFIED", "DEALER", dealer_id)