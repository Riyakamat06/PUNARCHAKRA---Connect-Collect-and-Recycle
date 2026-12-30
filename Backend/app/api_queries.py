"""
api_queries.py  -  the reads and small writes that the API needs on top of Ananya's
repository (Engine 1 - Data and Integrity).

WHO DOES WHAT
    app/repository/   Ananya's code. Every important CHANGE goes through it
                      (create listing, send/accept/reject/counter/cancel request,
                      pickup, weight, payment, rating, chat, timeline). Each of her
                      functions is one database transaction and writes an audit row.
    this file         the READS (lists, details, profile) and the small writes that
                      have no function of hers yet (users, dealer profile and rates,
                      listing details). It works on Ananya's tables and gives the
                      routes simple dictionaries with the field names of the API
                      (offered_rate, counter_rate, agreed_rate, weight_kg ...).

Names the database uses vs the names the API shows
    categories   "Metal", "E-waste"            -> "metal", "e-waste"
    profiles     BEST_PRICE, NEAREST_TRUSTED   -> best_price, nearest_trusted
    weights      0 to 1 (0.40)                 -> 0 to 100 (40)
    dealer days  SET('MON',...)                -> list of numbers 0 = Monday ... 6 = Sunday
"""
import math
import os
from decimal import Decimal

from sqlalchemy import bindparam, text

from .domain.models import Dealer
from .repository import repository as core          # Ananya's functions

DAY_NAMES = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _one(conn, sql, **params):
    row = conn.execute(text(sql), params).mappings().first()
    return dict(row) if row else None


def _all(conn, sql, **params):
    return [dict(r) for r in conn.execute(text(sql), params).mappings()]


def _run(conn, sql, **params):
    return conn.execute(text(sql), params)


def days_to_set(days) -> str:
    """[0, 2] -> 'MON,WED' (the value stored in dealers.available_days)."""
    return ",".join(DAY_NAMES[d] for d in sorted(set(days)))


def set_to_days(value) -> frozenset:
    """'MON,WED' (or a set) -> frozenset({0, 2})."""
    parts = value if isinstance(value, (set, frozenset, list, tuple)) else str(value or "").split(",")
    return frozenset(DAY_NAMES.index(p) for p in parts if p in DAY_NAMES)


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


def audit(conn, actor_id, action, entity_type, entity_id=None, details=None):
    """One line in the audit log. entity_id is required by the table (0 = none)."""
    _run(conn, """INSERT INTO audit_log (actor_id, action, entity_type, entity_id, details)
                  VALUES (:a, :act, :t, :i, :d)""",
         a=actor_id, act=action, t=entity_type.upper(), i=entity_id or 0, d=details)


def list_audit(conn, limit=100):
    return _all(conn, """SELECT a.*, u.name AS actor_name FROM audit_log a
                         LEFT JOIN users u ON u.user_id = a.actor_id ORDER BY a.log_id DESC LIMIT :n""", n=limit)


# ---------------------------------------------------------------------------
# Categories and ranking weights
# ---------------------------------------------------------------------------

_CATEGORY_SQL = """SELECT category_id, LOWER(name) AS name, 1 AS is_active,
                          requires_verified_dealer AS verified_only FROM categories"""


def list_categories(conn):
    return _all(conn, _CATEGORY_SQL + " ORDER BY category_id")


def get_category_by_name(conn, name):
    return _one(conn, _CATEGORY_SQL + " WHERE LOWER(name) = LOWER(:n)", n=name)


def get_profile_weights(conn, profile):
    """{'price': 40.0, ...} for best_price / nearest_trusted, or None if unknown."""
    rows = _all(conn, "SELECT factor_name, weight FROM ranking_weights WHERE profile_name = :p",
                p=profile.upper())
    return {r["factor_name"]: float(r["weight"]) * 100 for r in rows} if rows else None


def set_profile_weights(conn, profile, weights, admin_id=None):
    for factor, weight in weights.items():
        _run(conn, """INSERT INTO ranking_weights (profile_name, factor_name, weight, updated_by)
                      VALUES (:p, :f, :w, :u) ON DUPLICATE KEY UPDATE weight = :w, updated_by = :u""",
             p=profile.upper(), f=factor, w=round(float(weight) / 100, 3), u=admin_id)


def ranking_weights(profile):
    """The weights through Ananya's function (it checks that they add up to 1), as 0-100."""
    return {k: round(v * 100, 3) for k, v in core.get_ranking_weights(profile.upper()).items()}


# ---------------------------------------------------------------------------
# Dealers
# ---------------------------------------------------------------------------

_DEALER_SQL = """SELECT dealer_id, user_id, business_name, latitude, longitude, service_radius_km,
                        daily_capacity_kg AS capacity_kg, available_days, is_verified, is_active
                   FROM dealers"""


def get_dealer_by_user(conn, user_id):
    return _one(conn, _DEALER_SQL + " WHERE user_id = :u", u=user_id)


def get_dealer(conn, dealer_id):
    return _one(conn, _DEALER_SQL + " WHERE dealer_id = :d", d=dealer_id)


def create_dealer(conn, user_id, business_name, lat, lon, radius_km, capacity_kg, open_days) -> int:
    result = _run(conn, """INSERT INTO dealers (user_id, business_name, latitude, longitude,
                                                service_radius_km, daily_capacity_kg, available_days)
                           VALUES (:u, :b, :la, :lo, :r, :c, :d)""",
                  u=user_id, b=business_name, la=lat, lo=lon, r=radius_km, c=capacity_kg,
                  d=days_to_set(open_days))
    return result.lastrowid


def update_dealer(conn, dealer_id, **fields):
    columns = {"business_name": "business_name", "latitude": "latitude", "longitude": "longitude",
               "service_radius_km": "service_radius_km", "capacity_kg": "daily_capacity_kg"}
    sets, params = [], {"dealer_id": dealer_id}
    for key, value in fields.items():
        if key in columns:
            sets.append(f"{columns[key]} = :{key}")
            params[key] = value
        elif key == "open_days":
            sets.append("available_days = :open_days")
            params["open_days"] = days_to_set(value)
    if sets:
        _run(conn, f"UPDATE dealers SET {', '.join(sets)} WHERE dealer_id = :dealer_id", **params)


def get_dealer_names(conn, dealer_ids):
    """{dealer_id: business_name} for a list of ids."""
    if not dealer_ids:
        return {}
    query = text("SELECT dealer_id, business_name FROM dealers WHERE dealer_id IN :ids"
                 ).bindparams(bindparam("ids", expanding=True))
    return {r["dealer_id"]: r["business_name"]
            for r in conn.execute(query, {"ids": list(dealer_ids)}).mappings()}


def set_dealer_verified(conn, dealer_id, admin_id):
    _run(conn, "UPDATE dealers SET is_verified = 1, verified_by = :a, verified_at = NOW() "
               "WHERE dealer_id = :d", a=admin_id, d=dealer_id)


def set_rate(conn, dealer_id, category_id, rate_per_kg):
    """The dealer accepts this category and offers this rate (one current rate per category)."""
    _run(conn, "INSERT IGNORE INTO dealer_materials (dealer_id, category_id) VALUES (:d, :c)",
         d=dealer_id, c=category_id)
    _run(conn, """INSERT INTO dealer_rates (dealer_id, category_id, price_per_kg) VALUES (:d, :c, :r)
                  ON DUPLICATE KEY UPDATE price_per_kg = :r""", d=dealer_id, c=category_id, r=rate_per_kg)


def dealer_rates(conn, dealer_id):
    """The dealer's current rate for every category it accepts."""
    return _all(conn, """SELECT LOWER(c.name) AS category, r.price_per_kg AS rate_per_kg
                           FROM dealer_rates r JOIN categories c ON c.category_id = r.category_id
                          WHERE r.dealer_id = :d ORDER BY c.category_id""", d=dealer_id)


def dealer_stats(conn, dealer_id):
    """(finished pickups, completion %, average rating) of one dealer."""
    row = _one(conn, """
        SELECT (SELECT COUNT(*) FROM requests q WHERE q.dealer_id = :d AND q.status = 'PAID') AS finished,
               (SELECT COUNT(*) FROM requests q WHERE q.dealer_id = :d
                   AND q.status IN ('ACCEPTED','PICKED_UP','PAID')) AS accepted,
               (SELECT AVG(stars) FROM ratings WHERE dealer_id = :d) AS avg_rating""", d=dealer_id)
    finished, accepted = int(row["finished"]), int(row["accepted"])
    completion = round(100.0 * finished / accepted, 1) if accepted else 0.0
    rating = float(row["avg_rating"]) if row["avg_rating"] is not None else None
    return finished, completion, rating


# --- DEMO MODE ---------------------------------------------------------------
# The synthetic demo dealers and sellers (names end with "(demo)", e-mails end with @demo.in) live
# around Hubballi. With DEMO_VISIBLE=1 (the default) they are shown "around" whoever is looking, at
# the same distances and bearings from that person as they have from Hubballi, so every new
# account sees them. All the normal rules (ranking, radius, capacity, verification) still apply.
# Set DEMO_VISIBLE=0 for real use: then only real positions count.
DEMO_CENTRE = (15.3647, 75.1240)
_KM_LAT = 111.195


def demo_visible():
    return os.getenv("DEMO_VISIBLE", "1").strip().lower() not in ("0", "false", "no", "off")


def move_to(lat, lon, around_lat, around_lon):
    """Move a point that sits near Hubballi so it sits at the same offset around (around_lat, around_lon)."""
    d_north = (lat - DEMO_CENTRE[0]) * _KM_LAT
    d_east = (lon - DEMO_CENTRE[1]) * _KM_LAT * math.cos(math.radians(DEMO_CENTRE[0]))
    return (around_lat + d_north / _KM_LAT,
            around_lon + d_east / (_KM_LAT * math.cos(math.radians(around_lat))))


def search_dealers(category_name, category_id, lat, lon, search_km):
    """Candidate dealers for the ranking, as Engine 2 Dealer objects.

    Ananya's fetch_candidates does the database work (rough location box, material and
    rate join, reliability counts). The exact distance, radius, capacity and
    verification filters are Engine 2's job, so there is one copy of them.
    completion % = paid pickups / accepted requests (assumption to confirm with Ananya).
    """
    rows = list(core.fetch_candidates(category_id, lat, lon, search_km))
    if demo_visible():
        have = {r["dealer_id"] for r in rows}
        for row in core.fetch_candidates(category_id, DEMO_CENTRE[0], DEMO_CENTRE[1], 60):
            if row["dealer_id"] in have or not str(row["business_name"]).endswith("(demo)"):
                continue
            row = dict(row)
            row["latitude"], row["longitude"] = move_to(row["latitude"], row["longitude"], lat, lon)
            rows.append(row)
    dealers = []
    for row in rows:
        accepted = row["accepted_requests"]
        dealers.append(Dealer(
            dealer_id=row["dealer_id"], lat=row["latitude"], lon=row["longitude"],
            service_radius_km=row["service_radius_km"], capacity_kg=row["daily_capacity_kg"],
            is_verified=row["is_verified"], rates={category_name: row["price_per_kg"]},
            open_days=set_to_days(row["available_days"]), finished_pickups=row["completed_pickups"],
            completion_pct=round(100.0 * row["completed_pickups"] / accepted, 1) if accepted else 0.0,
            avg_rating=row["avg_rating"]))
    return dealers


# ---------------------------------------------------------------------------
# Listings
# ---------------------------------------------------------------------------

_LISTING_SQL = """
    SELECT l.listing_id, l.seller_id, l.category_id, l.est_weight_kg AS weight_kg, l.latitude, l.longitude,
           x.search_km, x.preferred_date, x.description, l.status, l.created_at, LOWER(c.name) AS category
      FROM listings l
      JOIN categories c ON c.category_id = l.category_id
      LEFT JOIN listing_extras x ON x.listing_id = l.listing_id"""


def add_listing_extras(conn, listing_id, search_km, preferred_date, description):
    _run(conn, """INSERT INTO listing_extras (listing_id, search_km, preferred_date, description)
                  VALUES (:i, :k, :d, :t)""", i=listing_id, k=search_km, d=preferred_date, t=description)


def get_listing(conn, listing_id):
    return _one(conn, _LISTING_SQL + " WHERE l.listing_id = :i", i=listing_id)


def list_listing_photos(conn, listing_id):
    return [r["photo_path"] for r in _all(
        conn, "SELECT photo_path FROM listing_photos WHERE listing_id = :l ORDER BY sort_order", l=listing_id)]


def list_seller_listings(conn, seller_id):
    return _all(conn, _LISTING_SQL + " WHERE l.seller_id = :s ORDER BY l.created_at DESC, l.listing_id DESC",
                s=seller_id)


def recent_listings(conn, seller_id, hours):
    """The seller's listings of the last `hours` hours (for the duplicate check)."""
    return _all(conn, _LISTING_SQL + " WHERE l.seller_id = :s AND l.created_at >= NOW() - INTERVAL :h HOUR",
                s=seller_id, h=int(hours))


# ---------------------------------------------------------------------------
# Requests (reading)
# ---------------------------------------------------------------------------

_REQUEST_SQL = """
    SELECT r.request_id, r.listing_id, r.dealer_id, r.status,
           r.price_at_request AS offered_rate, r.counter_price_per_kg AS counter_rate,
           r.agreed_price_per_kg AS agreed_rate, r.preferred_date, r.window_start, r.window_end,
           r.cancel_note, r.cancelled_from, r.ranking_profile, r.rank_position, r.created_at, r.updated_at,
           l.seller_id, l.est_weight_kg AS listing_weight_kg, l.status AS listing_status,
           LOWER(c.name) AS category, d.user_id AS dealer_user_id, d.business_name
      FROM requests r
      JOIN listings l ON l.listing_id = r.listing_id
      JOIN categories c ON c.category_id = l.category_id
      JOIN dealers d ON d.dealer_id = r.dealer_id"""


def get_request(conn, request_id):
    return _one(conn, _REQUEST_SQL + " WHERE r.request_id = :i", i=request_id)


def list_dealer_requests(conn, dealer_id, status=None):
    sql = _REQUEST_SQL + " WHERE r.dealer_id = :d" + (" AND r.status = :s" if status else "") + \
          " ORDER BY r.created_at DESC, r.request_id DESC"
    return _all(conn, sql, d=dealer_id, **({"s": status} if status else {}))


def list_seller_requests(conn, seller_id):
    return _all(conn, _REQUEST_SQL + " WHERE l.seller_id = :s ORDER BY r.created_at DESC, r.request_id DESC",
                s=seller_id)


def list_listing_requests(conn, listing_id):
    return _all(conn, _REQUEST_SQL + " WHERE r.listing_id = :l ORDER BY r.request_id", l=listing_id)


def existing_request(conn, listing_id, dealer_id):
    return _one(conn, "SELECT request_id FROM requests WHERE listing_id = :l AND dealer_id = :d",
                l=listing_id, d=dealer_id)


# ---------------------------------------------------------------------------
# Weight, review, payment, rating (reading)
# ---------------------------------------------------------------------------

_DECISION_OUT = {"APPROVED": "APPROVE_DEALER_WEIGHT", "CANCELLED": "CANCEL_PICKUP"}


def get_weight_record(conn, request_id):
    return _one(conn, """SELECT weight_id, request_id, estimated_weight_kg AS estimated_kg,
                                actual_weight_kg AS actual_kg, difference_pct,
                                (difference_pct > 10) AS is_mismatch, needs_review,
                                seller_decision AS seller_response, recorded_at
                           FROM weight_records WHERE request_id = :r""", r=request_id)


def get_review(conn, request_id):
    """The administrator's decision on a flagged weight, or None while nothing is decided."""
    row = _one(conn, """SELECT m.review_id, w.request_id, m.decision, m.note, m.reviewed_by, m.reviewed_at
                          FROM mismatch_reviews m JOIN weight_records w ON w.weight_id = m.weight_id
                         WHERE w.request_id = :r""", r=request_id)
    if row:
        row["decision"] = _DECISION_OUT.get(row["decision"], row["decision"])
    return row


def list_reviews(conn, pending_only=True):
    """Weight cases for the administrator: flagged weights, waiting (or all)."""
    rows = _all(conn, """
        SELECT w.request_id, w.estimated_weight_kg AS estimated_kg, w.actual_weight_kg AS actual_kg,
               w.difference_pct, w.seller_decision AS seller_response,
               IF(w.seller_decision = 'DISAGREE', 'SELLER_DISAGREED', 'ABOVE_LIMIT') AS reason,
               m.decision, m.note, m.reviewed_at, r.status AS request_status
          FROM weight_records w
          JOIN requests r ON r.request_id = w.request_id
          LEFT JOIN mismatch_reviews m ON m.weight_id = w.weight_id
         WHERE w.needs_review = 1 """ + ("AND m.review_id IS NULL AND r.status = 'PICKED_UP' " if pending_only else "") +
        "ORDER BY w.weight_id")
    for row in rows:
        row["decision"] = _DECISION_OUT.get(row["decision"], row["decision"])
    return rows


def get_payment(conn, request_id):
    return _one(conn, """SELECT payment_id, request_id, amount, method, reference, recorded_by, recorded_at
                           FROM payments WHERE request_id = :r""", r=request_id)


def get_rating(conn, request_id):
    return _one(conn, """SELECT rating_id, request_id, stars, review_text AS review, created_at
                           FROM ratings WHERE request_id = :r""", r=request_id)


# ---------------------------------------------------------------------------
# Profile summary (the numbers on the profile page)
# ---------------------------------------------------------------------------

def _status_counts(rows):
    counts = {s: 0 for s in ("REQUESTED", "COUNTER_OFFER", "ACCEPTED", "PICKED_UP", "PAID", "REJECTED", "CANCELLED")}
    for row in rows:
        counts[row["status"]] = int(row["n"])
    return counts


def summary(conn, user_id, role):
    """The figures for the logged-in person's profile page."""
    if role == "SELLER":
        by_status = _status_counts(_all(conn, """SELECT r.status, COUNT(*) AS n FROM requests r
                          JOIN listings l ON l.listing_id = r.listing_id
                         WHERE l.seller_id = :u GROUP BY r.status""", u=user_id))
        listings = _one(conn, """SELECT COUNT(*) AS total, SUM(status = 'OPEN') AS open_count,
                                        SUM(status = 'COMPLETED') AS completed FROM listings WHERE seller_id = :u""",
                        u=user_id)
        received = _one(conn, """SELECT COALESCE(SUM(p.amount), 0) AS total FROM payments p
                          JOIN requests r ON r.request_id = p.request_id
                          JOIN listings l ON l.listing_id = r.listing_id WHERE l.seller_id = :u""", u=user_id)
        return {"role": role, "listings_total": int(listings["total"] or 0),
                "listings_open": int(listings["open_count"] or 0),
                "listings_completed": int(listings["completed"] or 0),
                "requests_by_status": by_status, "requests_total": sum(by_status.values()),
                "total_received": float(received["total"])}
    if role == "DEALER":
        dealer = get_dealer_by_user(conn, user_id)
        if not dealer:
            return {"role": role, "profile_created": False}
        by_status = _status_counts(_all(conn, "SELECT status, COUNT(*) AS n FROM requests WHERE dealer_id = :d "
                                              "GROUP BY status", d=dealer["dealer_id"]))
        finished, completion, rating = dealer_stats(conn, dealer["dealer_id"])
        ratings = _one(conn, "SELECT COUNT(*) AS n FROM ratings WHERE dealer_id = :d", d=dealer["dealer_id"])
        paid = _one(conn, """SELECT COALESCE(SUM(p.amount), 0) AS total FROM payments p
                          JOIN requests r ON r.request_id = p.request_id WHERE r.dealer_id = :d""",
                    d=dealer["dealer_id"])
        return {"role": role, "profile_created": True, "business_name": dealer["business_name"],
                "is_verified": bool(dealer["is_verified"]), "requests_by_status": by_status,
                "requests_total": sum(by_status.values()), "finished_pickups": finished,
                "completion_pct": completion, "avg_rating": rating, "rating_count": int(ratings["n"]),
                "total_paid": float(paid["total"])}
    pending = list_reviews(conn, pending_only=True)
    counts = _one(conn, """SELECT (SELECT COUNT(*) FROM users) AS users, (SELECT COUNT(*) FROM dealers) AS dealers,
                                  (SELECT COUNT(*) FROM requests) AS requests""")
    return {"role": role, "pending_reviews": len(pending), "users_total": int(counts["users"]),
            "dealers_total": int(counts["dealers"]), "requests_total": int(counts["requests"])}


# ---------------------------------------------------------------------------
# Dealer view: open listings from sellers that fit this dealer
# ---------------------------------------------------------------------------

def dealer_opportunities(conn, dealer, limit=50):
    """Open listings the dealer could serve: material accepted, inside BOTH the dealer's service
    radius and the seller's search distance, weight within capacity, not yet requested from this
    dealer. E-waste only for verified dealers. Nearest first."""
    from .services.geo import haversine_km
    rows = _all(conn, """
        SELECT l.listing_id, l.est_weight_kg AS listing_weight_kg, l.latitude, l.longitude,
               LOWER(c.name) AS category, c.requires_verified_dealer AS verified_only, u.name AS seller_name, u.email AS seller_email,
               COALESCE(x.search_km, 10) AS search_km, x.preferred_date, x.description,
               r.price_per_kg AS your_rate
          FROM listings l
          JOIN categories c ON c.category_id = l.category_id
          JOIN dealer_materials dm ON dm.category_id = l.category_id AND dm.dealer_id = :d
          JOIN users u ON u.user_id = l.seller_id
          LEFT JOIN listing_extras x ON x.listing_id = l.listing_id
          LEFT JOIN dealer_rates r ON r.dealer_id = :d AND r.category_id = l.category_id
         WHERE l.status = 'OPEN'
           AND NOT EXISTS (SELECT 1 FROM requests q WHERE q.listing_id = l.listing_id AND q.dealer_id = :d)
         ORDER BY l.created_at DESC LIMIT 500""", d=dealer["dealer_id"])
    out = []
    for row in rows:
        if row["verified_only"] and not dealer["is_verified"]:
            continue
        lat, lon = float(row["latitude"]), float(row["longitude"])
        if demo_visible() and str(row.pop("seller_email", "")).endswith("@demo.in"):
            lat, lon = move_to(lat, lon, float(dealer["latitude"]), float(dealer["longitude"]))
            row["latitude"], row["longitude"] = round(lat, 6), round(lon, 6)
        row.pop("seller_email", None)
        km = haversine_km(float(dealer["latitude"]), float(dealer["longitude"]), lat, lon)
        if (km > float(dealer["service_radius_km"]) or km > float(row["search_km"])
                or float(row["listing_weight_kg"]) > float(dealer["capacity_kg"])):
            continue
        row["distance_km"] = round(km, 3)
        out.append(row)
    out.sort(key=lambda r: (r["distance_km"], r["listing_id"]))
    return out[:limit]
