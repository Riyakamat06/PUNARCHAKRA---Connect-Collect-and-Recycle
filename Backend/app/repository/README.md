# Repository layer (Engine 1: Data and Integrity)

The only code that talks to MySQL. Riya's ranking code and Tanushree's API import from here:

    from app.repository import fetch_candidates, get_ranking_weights, accept_request

## Setup
1. Load the database: `backend/db/schema.sql`, `triggers.sql`, `indexes.sql`, `seed_dummy_data.sql`, `procedures.sql` (this order, MySQL 8.0.16+). `schema.sql` is DEV ONLY: it deletes the tables first, never the database. A database loaded BEFORE 20 Dec can be upgraded with `additions.sql` (run once) instead.
2. `pip install -r backend/requirements-db.txt`
3. Set environment variables (never commit the password):
   `DB_HOST` (localhost), `DB_PORT` (3306), `DB_USER` (root), `DB_PASSWORD`, `DB_NAME` (punarchakra)
4. Run the tests from the `backend` folder: `pytest app/repository/tests -v`

## Functions
Every function is one transaction and writes an `audit_log` row. "user" means a `users.user_id`.

| Function | Who | What it does / returns |
|---|---|---|
| `create_user(name, email, phone, password_hash, role, allow_admin=False)` | register | stores a real user (pass a HASH); role SELLER or DEALER; duplicate email refused (ignores case); returns `user_id` |
| `get_user_by_email(email)` | login | row incl. `password_hash` and `is_active`, or `None`. Never send the hash to the browser |
| `get_user(user_id)` | /auth/me | safe profile without the hash |
| `create_dealer_profile(user_id, business_name, lat, lon, radius_km, capacity_kg, materials, available_days=None)` | dealer | dealer + materials + prices in one transaction; `materials={category_id: price_per_kg}`; starts unverified; returns `dealer_id` |
| `verify_dealer(dealer_id, admin_id)` | admin | marks verified (needed for e-waste) |
| `create_listing(seller_id, category_id, est_weight_kg, lat, lon, photo_paths, dup_key=None)` | seller | listing + 1 to 3 photos; returns `listing_id` |
| `fetch_candidates(category_id, seller_lat, seller_lon, max_distance_km)` | Engine 2 | raw dealers in a bounding box, with price, distance, availability, pickup/rating counts. Does NOT apply the hard filters |
| `get_ranking_weights(profile)` | Engine 2 | `{'price':..,'availability':..,'reliability':..,'distance':..}`; profile `BEST_PRICE` or `NEAREST_TRUSTED` |
| `create_request(seller_id, listing_id, dealer_id, preferred_date, window_start, window_end, ranking_profile=None, rank_position=None, score_snapshot=None)` | seller | one request per dealer; saves the dealer's current rate; returns `request_id` |
| `dealer_reject(request_id, dealer_user_id)` | dealer | status REJECTED |
| `dealer_counter(request_id, dealer_user_id, price, note=None)` | dealer | the ONE counter-offer; also posts a COUNTER message (price + note) in the same transaction |
| `seller_reject_counter(request_id, seller_id)` | seller | status REJECTED |
| `accept_request(request_id, user_id)` | dealer (new request) or seller (counter) | row-locked accept; returns agreed price (Decimal) |
| `cancel_request(request_id, actor_id, note=None)` | seller / dealer / admin | CANCELLED (this is "withdraw"); stores `cancel_note` and `cancelled_from`; BR-15: once PICKED_UP only an ADMIN may cancel; reopens the listing if it was accepted |
| `mark_picked_up(request_id, dealer_user_id)` | dealer | ACCEPTED -> PICKED_UP |
| `record_weight(request_id, dealer_user_id, actual_kg)` | dealer | `{'difference_pct', 'needs_review'}` |
| `seller_confirm_weight(request_id, seller_id, agree)` | seller | `{'needs_review'}` |
| `admin_review_weight(request_id, admin_id, 'APPROVED'/'CANCELLED', note)` | admin | note is required |
| `record_payment(request_id, recorded_by, method='CASH', reference=None)` | dealer / admin | method CASH / UPI / BANK_TRANSFER, reference required unless CASH; amount = actual weight x agreed rate; request PAID, listing COMPLETED; returns `payment_id` |
| `add_message(request_id, sender_id, body)` | seller / dealer | TEXT chat message; blocked for outsiders and after REJECTED / CANCELLED; returns `message_id` |
| `list_messages(request_id, user_id)` | seller / dealer / admin | chat, oldest first: message_id, sender_id, sender_name, sender_role, kind, body, amount_per_kg, created_at |
| `get_timeline(request_id, user_id)` | seller / dealer / admin | status history from audit_log: log_id, action, actor_id, actor_name, details, created_at |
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

- Weights are stored 0-1; the API multiplies by 100.
- Listing weight limit is 1 to 1000 kg (`ck_listings_weight`).