"""
repository.py  -  ALL the SQL of the project lives in this one file (Engine 1).

WHY ONE FILE
    The Logic engine (ranking, rules) never writes SQL, and the Interface engine
    (API routes) never writes SQL. They call the functions below. So a change in
    a table touches only this file, and the Gate 2 boundary "only Engine 1 talks
    to the database" is true in the code.

STYLE
    * Every query uses named parameters (:name). Values are NEVER pasted into
      the SQL text, which blocks SQL injection.
    * Every function receives `conn`, the connection of the current request
      (see db.py), so all the changes of one API call share one transaction.
"""

from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import bindparam, text

from . import config
from .domain.models import Dealer

WEEKDAY_BITS = range(7)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _one(conn, sql, **params):
    row = conn.execute(text(sql), params).mappings().first()
    return dict(row) if row else None


def _all(conn, sql, **params):
    return [dict(r) for r in conn.execute(text(sql), params).mappings().all()]


def _run(conn, sql, **params):
    return conn.execute(text(sql), params)


def days_to_mask(days) -> int:
    """[0, 2, 4] (Mon, Wed, Fri) -> 1 + 4 + 16 = 21."""
    return sum(1 << d for d in set(days))


def mask_to_days(mask: int) -> frozenset:
    """21 -> {0, 2, 4}."""
    return frozenset(d for d in WEEKDAY_BITS if mask & (1 << d))


# ---------------------------------------------------------------------------
# Users and audit
# ---------------------------------------------------------------------------

def create_user(conn, name, email, password_hash, role, phone=None) -> int:
    result = _run(conn, """INSERT INTO users (name, email, password_hash, role, phone)
                           VALUES (:name, :email, :ph, :role, :phone)""",
                  name=name, email=email.lower(), ph=password_hash, role=role, phone=phone)
    return result.lastrowid


def get_user_by_email(conn, email):
    return _one(conn, "SELECT * FROM users WHERE email = :e", e=email.lower())


def get_user(conn, user_id):
    return _one(conn, "SELECT * FROM users WHERE user_id = :i", i=user_id)


def audit(conn, user_id, action, entity, entity_id=None, details=None):
    _run(conn, """INSERT INTO audit_log (user_id, action, entity, entity_id, details)
                  VALUES (:u, :a, :e, :i, :d)""",
         u=user_id, a=action, e=entity, i=entity_id, d=details)


def list_audit(conn, limit=100):
    return _all(conn, "SELECT * FROM audit_log ORDER BY log_id DESC LIMIT :n", n=limit)


# ---------------------------------------------------------------------------
# Categories and ranking weights
# ---------------------------------------------------------------------------

def list_categories(conn, only_active=False):
    sql = "SELECT * FROM categories" + (" WHERE is_active = 1" if only_active else "") + " ORDER BY category_id"
    return _all(conn, sql)


def get_category_by_name(conn, name):
    return _one(conn, "SELECT * FROM categories WHERE name = :n", n=name)


def set_category_active(conn, category_id, active):
    _run(conn, "UPDATE categories SET is_active = :a WHERE category_id = :i", a=int(active), i=category_id)


def get_profile_weights(conn, profile):
    """{'price': 40.0, ...} from the ranking_weights table, or None if the profile is unknown."""
    rows = _all(conn, "SELECT factor, weight FROM ranking_weights WHERE profile_name = :p", p=profile)
    return {r["factor"]: float(r["weight"]) for r in rows} if rows else None


def set_profile_weights(conn, profile, weights):
    for factor, weight in weights.items():
        _run(conn, """INSERT INTO ranking_weights (profile_name, factor, weight)
                      VALUES (:p, :f, :w) ON DUPLICATE KEY UPDATE weight = :w""",
             p=profile, f=factor, w=weight)


# ---------------------------------------------------------------------------
# Dealers
# ---------------------------------------------------------------------------

def get_dealer_by_user(conn, user_id):
    return _one(conn, "SELECT * FROM dealers WHERE user_id = :u", u=user_id)


def get_dealer(conn, dealer_id):
    return _one(conn, "SELECT * FROM dealers WHERE dealer_id = :d", d=dealer_id)


def create_dealer(conn, user_id, business_name, lat, lon, radius_km, capacity_kg, open_days) -> int:
    result = _run(conn, """INSERT INTO dealers (user_id, business_name, latitude, longitude,
                                                service_radius_km, capacity_kg, open_days_mask)
                           VALUES (:u, :b, :la, :lo, :r, :c, :m)""",
                  u=user_id, b=business_name, la=lat, lo=lon, r=radius_km, c=capacity_kg,
                  m=days_to_mask(open_days))
    return result.lastrowid


def update_dealer(conn, dealer_id, **fields):
    allowed = {"business_name", "latitude", "longitude", "service_radius_km",
               "capacity_kg", "open_days_mask"}
    sets = [f"{k} = :{k}" for k in fields if k in allowed]
    if sets:
        _run(conn, f"UPDATE dealers SET {', '.join(sets)} WHERE dealer_id = :dealer_id",
             dealer_id=dealer_id, **{k: v for k, v in fields.items() if k in allowed})


def get_dealer_names(conn, dealer_ids):
    """{dealer_id: business_name} for a list of ids."""
    if not dealer_ids:
        return {}
    query = text("SELECT dealer_id, business_name FROM dealers WHERE dealer_id IN :ids"
                 ).bindparams(bindparam("ids", expanding=True))
    return {r["dealer_id"]: r["business_name"]
            for r in conn.execute(query, {"ids": list(dealer_ids)}).mappings()}


def set_dealer_verified(conn, dealer_id, verified=True):
    _run(conn, """UPDATE dealers SET is_verified = :v, verified_at = :t WHERE dealer_id = :d""",
         v=int(verified), t=datetime.now() if verified else None, d=dealer_id)


def set_rate(conn, dealer_id, category_id, rate_per_kg):
    """The dealer accepts this category and offers this rate (a new history row)."""
    _run(conn, "INSERT IGNORE INTO dealer_materials (dealer_id, category_id) VALUES (:d, :c)",
         d=dealer_id, c=category_id)
    _run(conn, "INSERT INTO dealer_rates (dealer_id, category_id, rate_per_kg) VALUES (:d, :c, :r)",
         d=dealer_id, c=category_id, r=rate_per_kg)


def current_rate(conn, dealer_id, category_id):
    row = _one(conn, """SELECT rate_per_kg FROM dealer_rates
                        WHERE dealer_id = :d AND category_id = :c
                        ORDER BY effective_at DESC, rate_id DESC LIMIT 1""",
               d=dealer_id, c=category_id)
    return row["rate_per_kg"] if row else None


def dealer_rates(conn, dealer_id):
    """The dealer's current rate for every category it accepts."""
    return _all(conn, """
        SELECT c.name AS category,
               (SELECT r.rate_per_kg FROM dealer_rates r
                 WHERE r.dealer_id = dm.dealer_id AND r.category_id = dm.category_id
                 ORDER BY r.effective_at DESC, r.rate_id DESC LIMIT 1) AS rate_per_kg
          FROM dealer_materials dm JOIN categories c ON c.category_id = dm.category_id
         WHERE dm.dealer_id = :d ORDER BY c.category_id""", d=dealer_id)


# The reliability figures of a dealer, worked out from the requests and ratings.
#   finished   = requests that reached PAID
#   cancelled  = requests cancelled AFTER being accepted
#   avg_rating = average of the seller ratings
_DEALER_STATS_SQL = """
    (SELECT COUNT(*) FROM requests q WHERE q.dealer_id = d.dealer_id AND q.status = 'PAID') AS finished,
    (SELECT COUNT(*) FROM requests q WHERE q.dealer_id = d.dealer_id AND q.status = 'CANCELLED'
        AND q.cancelled_from IN ('ACCEPTED', 'PICKED_UP')) AS cancelled,
    (SELECT AVG(ra.stars) FROM ratings ra WHERE ra.dealer_id = d.dealer_id) AS avg_rating
"""


def dealer_stats(conn, dealer_id):
    row = _one(conn, f"SELECT {_DEALER_STATS_SQL} FROM dealers d WHERE d.dealer_id = :d", d=dealer_id)
    return _stats_from_row(row)


def _stats_from_row(row):
    finished, cancelled = int(row["finished"]), int(row["cancelled"])
    completion = 100.0 * finished / (finished + cancelled) if finished + cancelled else 0.0
    rating = float(row["avg_rating"]) if row["avg_rating"] is not None else None
    return finished, round(completion, 1), rating


def load_dealers_for_search(conn, category_id, category_name, lat, lon, search_km):
    """Load the dealers that could possibly serve a listing, as Dealer objects.

    THE ROUGH LOCATION BOX [IDX-3]
        Only dealers inside a square of side 2 x search_km around the seller are
        loaded. The database uses the (latitude, longitude) index for this, so it
        does not read every dealer. The EXACT distance and the dealer's own radius
        are checked afterwards by the ranking code.
    THE CATEGORY FILTER [IDX-1]
        Joining dealer_materials keeps only dealers that accept the category.
    Because of these two steps, dealers outside the box or not accepting the
    category are never loaded, so they are not counted in `removed`.
    """
    lat_delta = search_km / 111.195
    # One degree of longitude is shorter than one of latitude away from the equator.
    from math import cos, radians
    lon_delta = search_km / (111.195 * max(cos(radians(lat)), 0.01))
    rows = _all(conn, f"""
        SELECT d.dealer_id, d.latitude, d.longitude, d.service_radius_km, d.capacity_kg,
               d.open_days_mask, d.is_verified,
               (SELECT r.rate_per_kg FROM dealer_rates r
                 WHERE r.dealer_id = d.dealer_id AND r.category_id = dm.category_id
                 ORDER BY r.effective_at DESC, r.rate_id DESC LIMIT 1) AS rate,
               {_DEALER_STATS_SQL}
          FROM dealers d
          JOIN dealer_materials dm ON dm.dealer_id = d.dealer_id AND dm.category_id = :cat
         WHERE d.latitude  BETWEEN :lat_lo AND :lat_hi
           AND d.longitude BETWEEN :lon_lo AND :lon_hi""",
        cat=category_id, lat_lo=lat - lat_delta, lat_hi=lat + lat_delta,
        lon_lo=lon - lon_delta, lon_hi=lon + lon_delta)

    dealers = []
    for row in rows:
        if row["rate"] is None:          # accepts the category but never set a rate
            continue
        finished, completion, rating = _stats_from_row(row)
        dealers.append(Dealer(
            dealer_id=row["dealer_id"], lat=float(row["latitude"]), lon=float(row["longitude"]),
            service_radius_km=float(row["service_radius_km"]), capacity_kg=float(row["capacity_kg"]),
            is_verified=bool(row["is_verified"]), rates={category_name: float(row["rate"])},
            open_days=mask_to_days(row["open_days_mask"]), finished_pickups=finished,
            completion_pct=completion, avg_rating=rating))
    return dealers


# ---------------------------------------------------------------------------
# Listings and photos
# ---------------------------------------------------------------------------

def create_listing(conn, seller_id, category_id, weight_kg, lat, lon, search_km,
                   preferred_date, description, photos) -> int:
    result = _run(conn, """INSERT INTO listings (seller_id, category_id, weight_kg, latitude, longitude,
                                                 search_km, preferred_date, description)
                           VALUES (:s, :c, :w, :la, :lo, :k, :d, :desc)""",
                  s=seller_id, c=category_id, w=weight_kg, la=lat, lo=lon, k=search_km,
                  d=preferred_date, desc=description)
    listing_id = result.lastrowid
    for order, path in enumerate(photos, start=1):
        _run(conn, "INSERT INTO listing_photos (listing_id, file_path, sort_order) VALUES (:l, :p, :o)",
             l=listing_id, p=path, o=order)
    return listing_id


_LISTING_SQL = """SELECT l.*, c.name AS category FROM listings l
                  JOIN categories c ON c.category_id = l.category_id"""


def get_listing(conn, listing_id, lock=False):
    return _one(conn, _LISTING_SQL + " WHERE l.listing_id = :i" + (" FOR UPDATE" if lock else ""),
                i=listing_id)


def list_listing_photos(conn, listing_id):
    return [r["file_path"] for r in _all(
        conn, "SELECT file_path FROM listing_photos WHERE listing_id = :l ORDER BY sort_order", l=listing_id)]


def list_seller_listings(conn, seller_id):
    return _all(conn, _LISTING_SQL + " WHERE l.seller_id = :s ORDER BY l.created_at DESC, l.listing_id DESC",
                s=seller_id)


def recent_listings(conn, seller_id, hours):
    """The seller's listings of the last `hours` hours (for the duplicate check, IDX-5)."""
    return _all(conn, _LISTING_SQL + """ WHERE l.seller_id = :s AND l.created_at >= :since""",
                s=seller_id, since=datetime.now() - timedelta(hours=hours))


def set_listing_status(conn, listing_id, status):
    _run(conn, "UPDATE listings SET status = :s WHERE listing_id = :i", s=status, i=listing_id)


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------

def create_request(conn, listing_id, dealer_id, offered_rate, preferred_date, window_start, window_end):
    """Insert one request. Returns its id, or None if this dealer was already asked."""
    exists = _one(conn, "SELECT request_id FROM requests WHERE listing_id = :l AND dealer_id = :d",
                  l=listing_id, d=dealer_id)
    if exists:
        return None
    result = _run(conn, """INSERT INTO requests (listing_id, dealer_id, offered_rate, preferred_date,
                                                 window_start, window_end)
                           VALUES (:l, :d, :r, :p, :ws, :we)""",
                  l=listing_id, d=dealer_id, r=offered_rate, p=preferred_date, ws=window_start, we=window_end)
    return result.lastrowid


_REQUEST_SQL = """
    SELECT r.*, l.seller_id, l.weight_kg AS listing_weight_kg, l.status AS listing_status,
           c.name AS category, d.user_id AS dealer_user_id, d.business_name
      FROM requests r
      JOIN listings l ON l.listing_id = r.listing_id
      JOIN categories c ON c.category_id = l.category_id
      JOIN dealers d ON d.dealer_id = r.dealer_id"""


def get_request(conn, request_id, lock=False):
    return _one(conn, _REQUEST_SQL + " WHERE r.request_id = :i" + (" FOR UPDATE" if lock else ""),
                i=request_id)


def update_request(conn, request_id, **fields):
    allowed = {"status", "counter_rate", "agreed_rate", "cancelled_from", "cancel_note"}
    fields = {k: v for k, v in fields.items() if k in allowed}
    sets = ", ".join(f"{k} = :{k}" for k in fields)
    _run(conn, f"UPDATE requests SET {sets} WHERE request_id = :request_id", request_id=request_id, **fields)


def list_dealer_requests(conn, dealer_id, status=None):
    sql = _REQUEST_SQL + " WHERE r.dealer_id = :d" + (" AND r.status = :s" if status else "") + \
          " ORDER BY r.created_at DESC, r.request_id DESC"
    return _all(conn, sql, d=dealer_id, **({"s": status} if status else {}))


def list_seller_requests(conn, seller_id):
    return _all(conn, _REQUEST_SQL + " WHERE l.seller_id = :s ORDER BY r.created_at DESC, r.request_id DESC",
                s=seller_id)


def list_listing_requests(conn, listing_id):
    return _all(conn, _REQUEST_SQL + " WHERE r.listing_id = :l ORDER BY r.request_id", l=listing_id)


# ---------------------------------------------------------------------------
# Weight, review, payment, rating
# ---------------------------------------------------------------------------

def create_weight_record(conn, request_id, estimated_kg, actual_kg, difference_pct, is_mismatch):
    _run(conn, """INSERT INTO weight_records (request_id, estimated_kg, actual_kg, difference_pct, is_mismatch)
                  VALUES (:r, :e, :a, :d, :m)""",
         r=request_id, e=estimated_kg, a=actual_kg, d=difference_pct, m=int(is_mismatch))


def get_weight_record(conn, request_id):
    return _one(conn, "SELECT * FROM weight_records WHERE request_id = :r", r=request_id)


def set_seller_response(conn, request_id, response):
    _run(conn, """UPDATE weight_records SET seller_response = :s, responded_at = :t
                  WHERE request_id = :r""", s=response, t=datetime.now(), r=request_id)


def create_review(conn, request_id, reason):
    _run(conn, "INSERT INTO mismatch_reviews (request_id, reason) VALUES (:r, :why)", r=request_id, why=reason)


def get_review(conn, request_id):
    return _one(conn, "SELECT * FROM mismatch_reviews WHERE request_id = :r", r=request_id)


def list_reviews(conn, pending_only=True):
    sql = """SELECT m.*, w.estimated_kg, w.actual_kg, w.difference_pct, w.seller_response
               FROM mismatch_reviews m JOIN weight_records w ON w.request_id = m.request_id"""
    return _all(conn, sql + (" WHERE m.decision IS NULL" if pending_only else "") + " ORDER BY m.review_id")


def decide_review(conn, request_id, decision, admin_id, note):
    _run(conn, """UPDATE mismatch_reviews SET decision = :d, admin_id = :a, note = :n, decided_at = :t
                  WHERE request_id = :r""", d=decision, a=admin_id, n=note, t=datetime.now(), r=request_id)


def create_payment(conn, request_id, final_weight_kg, rate_per_kg, amount: Decimal):
    _run(conn, """INSERT INTO payments (request_id, final_weight_kg, rate_per_kg, amount)
                  VALUES (:r, :w, :rate, :a)""", r=request_id, w=final_weight_kg, rate=rate_per_kg, a=amount)


def get_payment(conn, request_id):
    return _one(conn, "SELECT * FROM payments WHERE request_id = :r", r=request_id)


def create_rating(conn, request_id, dealer_id, seller_id, stars, review):
    _run(conn, """INSERT INTO ratings (request_id, dealer_id, seller_id, stars, review)
                  VALUES (:r, :d, :s, :st, :rv)""", r=request_id, d=dealer_id, s=seller_id, st=stars, rv=review)


def get_rating(conn, request_id):
    return _one(conn, "SELECT * FROM ratings WHERE request_id = :r", r=request_id)
