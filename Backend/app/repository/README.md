# Repository layer (Engine 1: Data and Integrity)

The only code that talks to MySQL. Riya's ranking code and Tanushree's API import from here:

    from app.repository import fetch_candidates, get_ranking_weights, accept_request

## Setup
1. Load the database: `backend/db/schema.sql`, `triggers.sql`, `indexes.sql`, `seed_dummy_data.sql`, `procedures.sql` (this order, MySQL 8.0.16+).
2. `pip install -r backend/requirements-db.txt`
3. Set environment variables (never commit the password):
   `DB_HOST` (localhost), `DB_PORT` (3306), `DB_USER` (root), `DB_PASSWORD`, `DB_NAME` (punarchakra)
4. Run the tests from the `backend` folder: `pytest app/repository/tests -v`

## Functions
Every function is one transaction and writes an `audit_log` row. "user" means a `users.user_id`.

| Function | Who | What it does / returns |
|---|---|---|
| `create_listing(seller_id, category_id, est_weight_kg, lat, lon, photo_paths, dup_key=None)` | seller | listing + 1 to 3 photos; returns `listing_id` |
| `fetch_candidates(category_id, seller_lat, seller_lon, max_distance_km)` | Engine 2 | raw dealers in a bounding box, with price, distance, availability, pickup/rating counts. Does NOT apply the hard filters |
| `get_ranking_weights(profile)` | Engine 2 | `{'price':..,'availability':..,'reliability':..,'distance':..}`; profile `BEST_PRICE` or `NEAREST_TRUSTED` |
| `create_request(seller_id, listing_id, dealer_id, preferred_date, window_start, window_end, ranking_profile=None, rank_position=None, score_snapshot=None)` | seller | one request per dealer; saves the dealer's current rate; returns `request_id` |
| `dealer_reject(request_id, dealer_user_id)` | dealer | status REJECTED |
| `dealer_counter(request_id, dealer_user_id, price)` | dealer | the ONE counter-offer |
| `seller_reject_counter(request_id, seller_id)` | seller | status REJECTED |
| `accept_request(request_id, user_id)` | dealer (new request) or seller (counter) | row-locked accept; returns agreed price (Decimal) |
| `cancel_request(request_id, actor_id)` | seller / dealer / admin | CANCELLED (this is "withdraw"); reopens the listing if it was accepted |
| `mark_picked_up(request_id, dealer_user_id)` | dealer | ACCEPTED -> PICKED_UP |
| `record_weight(request_id, dealer_user_id, actual_kg)` | dealer | `{'difference_pct', 'needs_review'}` |
| `seller_confirm_weight(request_id, seller_id, agree)` | seller | `{'needs_review'}` |
| `admin_review_weight(request_id, admin_id, 'APPROVED'/'CANCELLED', note)` | admin | note is required |
| `record_payment(request_id, recorded_by, method='CASH')` | dealer / admin | amount = actual weight x agreed rate; request PAID, listing COMPLETED; returns Decimal |
| `add_rating(request_id, seller_id, stars, text=None)` | seller | only after PAID |

## Errors (map them to HTTP answers in the API)
`NotFoundError` (404) | `NotAllowedError` (403, wrong person) | `DatabaseRuleError` (409/422, database refused; `.message` says why)

## Decisions still to confirm with the team
- Cancelling an accepted request (or an admin cancelling after a weight review) reopens the listing (status OPEN).
- Accepting one request cancels the other pending requests on that listing.
- Who may record a payment: the dealer or an admin.
- The 10% weight limit is inside `weight_records.needs_review` in schema.sql.
- `dealers.available_days` holds availability (there is no slot table).
- The reliability score is NOT calculated here. `fetch_candidates` returns the raw counts for Engine 2.