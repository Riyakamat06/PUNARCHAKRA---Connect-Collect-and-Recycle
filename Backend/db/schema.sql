-- =====================================================================
-- Punarchakra - schema.sql   (Engine 1: Data and Integrity)
-- Matches the UPDATED design: 14 tables, no pickup/slot tables,
-- request status lives in `requests`, 4 ranking factors, 2 profiles.
-- Needs MySQL 8.0.16+ (working CHECK constraints).
-- Run order: schema.sql -> triggers.sql -> indexes.sql -> seed_dummy_data.sql
-- DEV ONLY: this file deletes all 15 tables (and their data) before recreating them.
-- It never drops the database itself.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS punarchakra CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE punarchakra;

-- DEV ONLY - deletes data. Children first, parents last.
DROP TABLE IF EXISTS audit_log;
DROP TABLE IF EXISTS mismatch_reviews;
DROP TABLE IF EXISTS ratings;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS weight_records;
DROP TABLE IF EXISTS request_messages;
DROP TABLE IF EXISTS requests;
DROP TABLE IF EXISTS listing_photos;
DROP TABLE IF EXISTS listings;
DROP TABLE IF EXISTS ranking_weights;
DROP TABLE IF EXISTS dealer_rates;
DROP TABLE IF EXISTS dealer_materials;
DROP TABLE IF EXISTS dealers;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS users;

-- 1. users ------------------------------------------------------------
CREATE TABLE users (
    user_id       INT AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    email         VARCHAR(150) NOT NULL,
    phone         VARCHAR(15),
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(10)  NOT NULL,
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_role  CHECK (role IN ('SELLER','DEALER','ADMIN'))
) ENGINE=InnoDB;

-- 2. categories (Metal, Wood, E-waste, Glass, Plastic) ------------------
CREATE TABLE categories (
    category_id              INT AUTO_INCREMENT PRIMARY KEY,
    name                     VARCHAR(50) NOT NULL,
    requires_verified_dealer BOOLEAN     NOT NULL DEFAULT FALSE,   -- TRUE for E-waste
    CONSTRAINT uq_categories_name UNIQUE (name)
) ENGINE=InnoDB;

-- 3. dealers -----------------------------------------------------------
-- available_days is PROPOSED (not in the summary): the ranking's availability
-- score needs "is the dealer available on the seller's preferred day", and
-- there is no slot table, so the weekdays live here. Confirm with the team.
CREATE TABLE dealers (
    dealer_id         INT AUTO_INCREMENT PRIMARY KEY,
    user_id           INT           NOT NULL,
    business_name     VARCHAR(120)  NOT NULL,
    latitude          DECIMAL(9,6)  NOT NULL,
    longitude         DECIMAL(9,6)  NOT NULL,
    service_radius_km DECIMAL(6,2)  NOT NULL,
    daily_capacity_kg DECIMAL(10,2) NOT NULL,
    available_days    SET('MON','TUE','WED','THU','FRI','SAT','SUN')
                      NOT NULL DEFAULT 'MON,TUE,WED,THU,FRI,SAT,SUN',
    is_verified       BOOLEAN       NOT NULL DEFAULT FALSE,
    verified_by       INT           NULL,
    verified_at       DATETIME      NULL,
    is_active         BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_dealers_user     UNIQUE (user_id),
    CONSTRAINT fk_dealers_user     FOREIGN KEY (user_id)     REFERENCES users(user_id),
    CONSTRAINT fk_dealers_verifier FOREIGN KEY (verified_by) REFERENCES users(user_id),
    CONSTRAINT ck_dealers_radius   CHECK (service_radius_km > 0),
    CONSTRAINT ck_dealers_capacity CHECK (daily_capacity_kg > 0),
    CONSTRAINT ck_dealers_lat      CHECK (latitude  BETWEEN -90  AND 90),
    CONSTRAINT ck_dealers_lon      CHECK (longitude BETWEEN -180 AND 180),
    -- a verified dealer must say who verified and when
    CONSTRAINT ck_dealers_verified CHECK (is_verified = FALSE OR (verified_by IS NOT NULL AND verified_at IS NOT NULL))
) ENGINE=InnoDB;

-- 4. dealer_materials (which categories a dealer accepts) --------------
CREATE TABLE dealer_materials (
    dealer_id   INT NOT NULL,
    category_id INT NOT NULL,
    PRIMARY KEY (dealer_id, category_id),
    CONSTRAINT fk_dm_dealer   FOREIGN KEY (dealer_id)   REFERENCES dealers(dealer_id),
    CONSTRAINT fk_dm_category FOREIGN KEY (category_id) REFERENCES categories(category_id)
) ENGINE=InnoDB;

-- 5. dealer_rates (live price per kg; only for accepted materials) ------
CREATE TABLE dealer_rates (
    rate_id      INT AUTO_INCREMENT PRIMARY KEY,
    dealer_id    INT           NOT NULL,
    category_id  INT           NOT NULL,
    price_per_kg DECIMAL(10,2) NOT NULL,
    updated_at   TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_rates_dealer_cat UNIQUE (dealer_id, category_id),
    CONSTRAINT fk_rates_material FOREIGN KEY (dealer_id, category_id)
        REFERENCES dealer_materials(dealer_id, category_id),
    CONSTRAINT ck_rates_price CHECK (price_per_kg > 0)
) ENGINE=InnoDB;

-- 6. listings ----------------------------------------------------------
CREATE TABLE listings (
    listing_id    INT AUTO_INCREMENT PRIMARY KEY,
    seller_id     INT           NOT NULL,
    category_id   INT           NOT NULL,
    est_weight_kg DECIMAL(10,2) NOT NULL,
    latitude      DECIMAL(9,6)  NOT NULL,
    longitude     DECIMAL(9,6)  NOT NULL,
    status        VARCHAR(10)   NOT NULL DEFAULT 'OPEN',
    dup_key       VARCHAR(120)  NULL,            -- used by duplicate-listing detection
    created_at    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_listings_seller   FOREIGN KEY (seller_id)   REFERENCES users(user_id),
    CONSTRAINT fk_listings_category FOREIGN KEY (category_id) REFERENCES categories(category_id),
    CONSTRAINT ck_listings_weight   CHECK (est_weight_kg >= 1 AND est_weight_kg <= 1000),
    CONSTRAINT ck_listings_lat      CHECK (latitude  BETWEEN -90  AND 90),
    CONSTRAINT ck_listings_lon      CHECK (longitude BETWEEN -180 AND 180),
    CONSTRAINT ck_listings_status   CHECK (status IN ('OPEN','ACCEPTED','COMPLETED','CANCELLED'))
) ENGINE=InnoDB;

-- 7. listing_photos (1 to 3 per listing) --------------------------------
-- Max 3 is enforced here (sort_order 1..3 + UNIQUE). Min 1 is enforced in
-- triggers.sql: a request cannot be created for a listing with no photo.
CREATE TABLE listing_photos (
    photo_id   INT AUTO_INCREMENT PRIMARY KEY,
    listing_id INT          NOT NULL,
    photo_path VARCHAR(255) NOT NULL,
    sort_order TINYINT      NOT NULL,
    CONSTRAINT uq_photos_listing_order UNIQUE (listing_id, sort_order),
    CONSTRAINT fk_photos_listing FOREIGN KEY (listing_id) REFERENCES listings(listing_id),
    CONSTRAINT ck_photos_order   CHECK (sort_order BETWEEN 1 AND 3)
) ENGINE=InnoDB;

-- 8. requests (also holds status, counter-offer and preferred window) ---
-- Status flow: REQUESTED -> ACCEPTED -> PICKED_UP -> PAID
--   branches : REJECTED, COUNTER_OFFER (one round only), CANCELLED
-- accepted_listing_id is a generated column. It equals listing_id only while
-- the request is ACCEPTED / PICKED_UP / PAID, and it is UNIQUE, so the database
-- itself refuses a second accepted request for the same listing.
CREATE TABLE requests (
    request_id           INT AUTO_INCREMENT PRIMARY KEY,
    listing_id           INT           NOT NULL,
    dealer_id            INT           NOT NULL,
    status               VARCHAR(14)   NOT NULL DEFAULT 'REQUESTED',
    ranking_profile      VARCHAR(16)   NULL,
    rank_position        INT           NULL,
    score_snapshot       DECIMAL(7,4)  NULL,
    price_at_request     DECIMAL(10,2) NOT NULL,       -- dealer's rate when the request was sent
    counter_price_per_kg DECIMAL(10,2) NULL,           -- the one allowed counter-offer
    agreed_price_per_kg  DECIMAL(10,2) NULL,           -- set when ACCEPTED
    preferred_date       DATE          NOT NULL,
    window_start         TIME          NOT NULL,
    window_end           TIME          NOT NULL,
    cancel_note          VARCHAR(300)  NULL,           -- why it was cancelled
    cancelled_from       VARCHAR(14)   NULL,           -- status before cancelling
    created_at           TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    accepted_listing_id  INT GENERATED ALWAYS AS
        (CASE WHEN status IN ('ACCEPTED','PICKED_UP','PAID') THEN listing_id ELSE NULL END) STORED,
    CONSTRAINT uq_requests_listing_dealer UNIQUE (listing_id, dealer_id),
    CONSTRAINT uq_requests_one_accepted   UNIQUE (accepted_listing_id),
    CONSTRAINT fk_requests_listing FOREIGN KEY (listing_id) REFERENCES listings(listing_id),
    CONSTRAINT fk_requests_dealer  FOREIGN KEY (dealer_id)  REFERENCES dealers(dealer_id),
    CONSTRAINT ck_requests_status  CHECK (status IN
        ('REQUESTED','COUNTER_OFFER','ACCEPTED','PICKED_UP','PAID','REJECTED','CANCELLED')),
    CONSTRAINT ck_requests_profile CHECK (ranking_profile IS NULL OR ranking_profile IN ('BEST_PRICE','NEAREST_TRUSTED')),
    CONSTRAINT ck_requests_rank    CHECK (rank_position IS NULL OR rank_position BETWEEN 1 AND 10),
    CONSTRAINT ck_requests_prices  CHECK (price_at_request > 0
        AND (counter_price_per_kg IS NULL OR counter_price_per_kg > 0)
        AND (agreed_price_per_kg  IS NULL OR agreed_price_per_kg  > 0)),
    CONSTRAINT ck_requests_window  CHECK (window_end > window_start),
    CONSTRAINT ck_requests_counter CHECK (status <> 'COUNTER_OFFER' OR counter_price_per_kg IS NOT NULL),
    CONSTRAINT ck_requests_agreed  CHECK (status NOT IN ('ACCEPTED','PICKED_UP','PAID') OR agreed_price_per_kg IS NOT NULL)
) ENGINE=InnoDB;

-- 9. weight_records (dealer enters actual weight, seller agrees/disagrees)
-- The mismatch limit 10% is PROVISIONAL (to be updated after interviews).
-- If the team changes it, change the number 10 in needs_review below.
-- (NULLIF avoids a divide-by-zero while MySQL fills the row before the trigger runs.)
CREATE TABLE weight_records (
    weight_id           INT AUTO_INCREMENT PRIMARY KEY,
    request_id          INT           NOT NULL,
    estimated_weight_kg DECIMAL(10,2) NOT NULL,
    actual_weight_kg    DECIMAL(10,2) NOT NULL,
    seller_decision     VARCHAR(8)    NULL,
    recorded_at         TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    difference_pct DECIMAL(8,2) GENERATED ALWAYS AS
        (ROUND(ABS(actual_weight_kg - estimated_weight_kg) / NULLIF(estimated_weight_kg, 0) * 100, 2)) STORED,
    needs_review   TINYINT(1)   GENERATED ALWAYS AS
        (IF(difference_pct > 10 OR IFNULL(seller_decision,'') = 'DISAGREE', 1, 0)) STORED,
    CONSTRAINT uq_weight_request UNIQUE (request_id),
    CONSTRAINT fk_weight_request FOREIGN KEY (request_id) REFERENCES requests(request_id),
    CONSTRAINT ck_weight_est      CHECK (estimated_weight_kg > 0),
    CONSTRAINT ck_weight_actual   CHECK (actual_weight_kg > 0),
    CONSTRAINT ck_weight_decision CHECK (seller_decision IS NULL OR seller_decision IN ('AGREE','DISAGREE'))
) ENGINE=InnoDB;

-- 9b. request_messages (chat between seller and dealer; a COUNTER message carries a price)
CREATE TABLE request_messages (
    message_id    BIGINT AUTO_INCREMENT PRIMARY KEY,
    request_id    INT           NOT NULL,
    sender_id     INT           NOT NULL,
    kind          ENUM('TEXT','COUNTER') NOT NULL,
    body          VARCHAR(500)  NULL,
    amount_per_kg DECIMAL(10,2) NULL,
    created_at    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_messages_request_time (request_id, created_at),
    CONSTRAINT fk_messages_request FOREIGN KEY (request_id) REFERENCES requests(request_id),
    CONSTRAINT fk_messages_sender  FOREIGN KEY (sender_id)  REFERENCES users(user_id),
    CONSTRAINT ck_messages_counter CHECK (kind <> 'COUNTER' OR (amount_per_kg IS NOT NULL AND amount_per_kg > 0)),
    CONSTRAINT ck_messages_text    CHECK (kind <> 'TEXT' OR (body IS NOT NULL AND CHAR_LENGTH(TRIM(body)) > 0))
    -- "sender must be the seller or the dealer, and the request must be open" is in triggers.sql
) ENGINE=InnoDB;

-- 10. payments (the platform only RECORDS payments) ---------------------
CREATE TABLE payments (
    payment_id  INT AUTO_INCREMENT PRIMARY KEY,
    request_id  INT           NOT NULL,
    amount      DECIMAL(10,2) NOT NULL,
    method      VARCHAR(20)   NOT NULL DEFAULT 'CASH',
    reference   VARCHAR(60)   NULL,
    recorded_by INT           NOT NULL,
    recorded_at TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_payments_request UNIQUE (request_id),
    CONSTRAINT fk_payments_request  FOREIGN KEY (request_id)  REFERENCES requests(request_id),
    CONSTRAINT fk_payments_recorder FOREIGN KEY (recorded_by) REFERENCES users(user_id),
    CONSTRAINT ck_payments_amount   CHECK (amount > 0),
    CONSTRAINT ck_payments_method   CHECK (method IN ('CASH','UPI','BANK_TRANSFER')),
    CONSTRAINT ck_payments_reference CHECK (method = 'CASH' OR (reference IS NOT NULL AND CHAR_LENGTH(TRIM(reference)) > 0))
    -- amount = final weight x agreed rate is enforced in triggers.sql
) ENGINE=InnoDB;

-- 11. ratings -----------------------------------------------------------
CREATE TABLE ratings (
    rating_id   INT AUTO_INCREMENT PRIMARY KEY,
    request_id  INT          NOT NULL,
    dealer_id   INT          NOT NULL,
    seller_id   INT          NOT NULL,
    stars       TINYINT      NOT NULL,
    review_text VARCHAR(500),
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_ratings_request UNIQUE (request_id),
    CONSTRAINT fk_ratings_request FOREIGN KEY (request_id) REFERENCES requests(request_id),
    CONSTRAINT fk_ratings_dealer  FOREIGN KEY (dealer_id)  REFERENCES dealers(dealer_id),
    CONSTRAINT fk_ratings_seller  FOREIGN KEY (seller_id)  REFERENCES users(user_id),
    CONSTRAINT ck_ratings_stars   CHECK (stars BETWEEN 1 AND 5)
) ENGINE=InnoDB;

-- 12. ranking_weights (4 factors x 2 profiles) ---------------------------
-- The four weights of one profile must add up to 1.000; a single-row CHECK
-- cannot test that, so the backend checks it before saving.
CREATE TABLE ranking_weights (
    weight_id    INT AUTO_INCREMENT PRIMARY KEY,
    profile_name VARCHAR(16)  NOT NULL,
    factor_name  VARCHAR(12)  NOT NULL,
    weight       DECIMAL(4,3) NOT NULL,
    updated_by   INT          NULL,
    updated_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_rw_profile_factor UNIQUE (profile_name, factor_name),
    CONSTRAINT fk_rw_user    FOREIGN KEY (updated_by) REFERENCES users(user_id),
    CONSTRAINT ck_rw_profile CHECK (profile_name IN ('BEST_PRICE','NEAREST_TRUSTED')),
    CONSTRAINT ck_rw_factor  CHECK (factor_name IN ('price','availability','reliability','distance')),
    CONSTRAINT ck_rw_weight  CHECK (weight BETWEEN 0 AND 1)
) ENGINE=InnoDB;

-- 13. mismatch_reviews (admin decision on a weight mismatch) -------------
CREATE TABLE mismatch_reviews (
    review_id   INT AUTO_INCREMENT PRIMARY KEY,
    weight_id   INT          NOT NULL,
    reviewed_by INT          NOT NULL,
    decision    VARCHAR(10)  NOT NULL,
    note        VARCHAR(255) NOT NULL,
    reviewed_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_review_weight UNIQUE (weight_id),
    CONSTRAINT fk_review_weight   FOREIGN KEY (weight_id)   REFERENCES weight_records(weight_id),
    CONSTRAINT fk_review_reviewer FOREIGN KEY (reviewed_by) REFERENCES users(user_id),
    CONSTRAINT ck_review_decision CHECK (decision IN ('APPROVED','CANCELLED')),
    CONSTRAINT ck_review_note     CHECK (CHAR_LENGTH(TRIM(note)) > 0)
) ENGINE=InnoDB;

-- 14. audit_log (append-only; protected by triggers) ---------------------
CREATE TABLE audit_log (
    log_id      BIGINT AUTO_INCREMENT PRIMARY KEY,
    actor_id    INT          NOT NULL,
    action      VARCHAR(50)  NOT NULL,
    entity_type VARCHAR(30)  NOT NULL,
    entity_id   INT          NOT NULL,
    details     VARCHAR(500),
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_actor FOREIGN KEY (actor_id) REFERENCES users(user_id)
) ENGINE=InnoDB;