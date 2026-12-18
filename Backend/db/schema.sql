-- ============================================================================
-- schema.sql  -  Punarchakra database (Engine 1: Data and Integrity)
--
-- 14 tables, the 6 agreed indexes (marked [IDX-1] ... [IDX-6]), and the rules
-- that the database itself enforces (CHECK, UNIQUE, foreign keys).
--
-- Needs MySQL 8.0.16 or later (earlier versions ignore CHECK constraints).
-- Also runs on MariaDB 10.5 or later.
--
-- RUN:   mysql -u root -p < db/schema.sql
--
-- DESIGN NOTES
--   * Status lives on the REQUEST. There is no pickup table and no slot table.
--   * One accepted request per listing is enforced by the generated column
--     requests.active_listing_id + its UNIQUE index (see requests below).
--   * Money and weights are DECIMAL, never FLOAT, so amounts are exact.
--   * Dealer open days are stored as a bit mask: bit 0 = Monday ... bit 6 = Sunday.
--     (Monday + Tuesday open = 1 + 2 = 3.  Every day open = 127.)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS punarchakra
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE punarchakra;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS audit_log, mismatch_reviews, ranking_weights, ratings, payments,
                     weight_records, requests, listing_photos, listings, dealer_rates,
                     dealer_materials, dealers, categories, users;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. users: sellers, dealers and administrators share one login table ---------
CREATE TABLE users (
  user_id        INT AUTO_INCREMENT PRIMARY KEY,
  name           VARCHAR(100) NOT NULL,
  email          VARCHAR(150) NOT NULL,
  password_hash  VARCHAR(255) NOT NULL,
  role           ENUM('SELLER','DEALER','ADMIN') NOT NULL,
  phone          VARCHAR(20),
  is_active      TINYINT(1) NOT NULL DEFAULT 1,
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_users_email (email)                        -- [IDX-6] fast login, no duplicate emails
) ENGINE=InnoDB;

-- 2. categories: metal, wood, e-waste, glass, plastic -------------------------
CREATE TABLE categories (
  category_id    INT AUTO_INCREMENT PRIMARY KEY,
  name           VARCHAR(40) NOT NULL UNIQUE,
  is_active      TINYINT(1) NOT NULL DEFAULT 1,
  verified_only  TINYINT(1) NOT NULL DEFAULT 0              -- 1 = only verified dealers (e-waste)
) ENGINE=InnoDB;

-- 3. dealers: one row per dealer user ----------------------------------------
CREATE TABLE dealers (
  dealer_id          INT AUTO_INCREMENT PRIMARY KEY,
  user_id            INT NOT NULL UNIQUE,
  business_name      VARCHAR(120) NOT NULL,
  latitude           DECIMAL(9,6) NOT NULL,
  longitude          DECIMAL(9,6) NOT NULL,
  service_radius_km  DECIMAL(6,2) NOT NULL,
  capacity_kg        DECIMAL(10,2) NOT NULL,
  open_days_mask     TINYINT UNSIGNED NOT NULL DEFAULT 127,
  is_verified        TINYINT(1) NOT NULL DEFAULT 0,
  verified_at        DATETIME NULL,
  CONSTRAINT fk_dealers_user FOREIGN KEY (user_id) REFERENCES users(user_id),
  CONSTRAINT ck_dealers_lat  CHECK (latitude BETWEEN -90 AND 90),
  CONSTRAINT ck_dealers_lon  CHECK (longitude BETWEEN -180 AND 180),
  CONSTRAINT ck_dealers_radius   CHECK (service_radius_km > 0),
  CONSTRAINT ck_dealers_capacity CHECK (capacity_kg > 0),
  CONSTRAINT ck_dealers_days     CHECK (open_days_mask BETWEEN 0 AND 127),
  KEY ix_dealers_location (latitude, longitude)             -- [IDX-3] rough location box before exact distance
) ENGINE=InnoDB;

-- 4. dealer_materials: which categories a dealer accepts ----------------------
CREATE TABLE dealer_materials (
  dealer_id    INT NOT NULL,
  category_id  INT NOT NULL,
  PRIMARY KEY (dealer_id, category_id),
  CONSTRAINT fk_dm_dealer   FOREIGN KEY (dealer_id)   REFERENCES dealers(dealer_id),
  CONSTRAINT fk_dm_category FOREIGN KEY (category_id) REFERENCES categories(category_id),
  KEY ix_dm_category_dealer (category_id, dealer_id)        -- [IDX-1] first filter: dealers of a category
) ENGINE=InnoDB;

-- 5. dealer_rates: rate history; the newest row per dealer+category is current -
CREATE TABLE dealer_rates (
  rate_id      INT AUTO_INCREMENT PRIMARY KEY,
  dealer_id    INT NOT NULL,
  category_id  INT NOT NULL,
  rate_per_kg  DECIMAL(10,2) NOT NULL,
  effective_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_dr_dealer   FOREIGN KEY (dealer_id)   REFERENCES dealers(dealer_id),
  CONSTRAINT fk_dr_category FOREIGN KEY (category_id) REFERENCES categories(category_id),
  CONSTRAINT ck_dr_rate     CHECK (rate_per_kg > 0),
  KEY ix_dr_latest (dealer_id, category_id, effective_at)   -- [IDX-2] latest price lookup
) ENGINE=InnoDB;

-- 6. listings: what a seller wants to sell -----------------------------------
CREATE TABLE listings (
  listing_id      INT AUTO_INCREMENT PRIMARY KEY,
  seller_id       INT NOT NULL,
  category_id     INT NOT NULL,
  weight_kg       DECIMAL(8,2) NOT NULL,
  latitude        DECIMAL(9,6) NOT NULL,
  longitude       DECIMAL(9,6) NOT NULL,
  search_km       DECIMAL(5,2) NOT NULL,
  preferred_date  DATE NOT NULL,
  description     VARCHAR(300),
  status          ENUM('OPEN','ASSIGNED','CLOSED') NOT NULL DEFAULT 'OPEN',
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_l_seller   FOREIGN KEY (seller_id)   REFERENCES users(user_id),
  CONSTRAINT fk_l_category FOREIGN KEY (category_id) REFERENCES categories(category_id),
  CONSTRAINT ck_l_weight   CHECK (weight_kg > 0 AND weight_kg <= 1000),   -- 1000 kg is PROVISIONAL
  CONSTRAINT ck_l_search   CHECK (search_km BETWEEN 1 AND 50),
  CONSTRAINT ck_l_lat      CHECK (latitude BETWEEN -90 AND 90),
  CONSTRAINT ck_l_lon      CHECK (longitude BETWEEN -180 AND 180),
  KEY ix_l_seller_date (seller_id, created_at)              -- [IDX-5] the seller's own listings
) ENGINE=InnoDB;

-- 7. listing_photos: 1 to 3 per listing (the maximum is enforced here, the minimum by the API)
CREATE TABLE listing_photos (
  photo_id    INT AUTO_INCREMENT PRIMARY KEY,
  listing_id  INT NOT NULL,
  file_path   VARCHAR(255) NOT NULL,
  sort_order  TINYINT NOT NULL,
  CONSTRAINT fk_lp_listing FOREIGN KEY (listing_id) REFERENCES listings(listing_id) ON DELETE CASCADE,
  CONSTRAINT ck_lp_order   CHECK (sort_order BETWEEN 1 AND 3),
  UNIQUE KEY uq_lp_order (listing_id, sort_order)           -- a 4th photo cannot be stored
) ENGINE=InnoDB;

-- 8. requests: the heart of the workflow; status lives here --------------------
CREATE TABLE requests (
  request_id      INT AUTO_INCREMENT PRIMARY KEY,
  listing_id      INT NOT NULL,
  dealer_id       INT NOT NULL,
  status          ENUM('REQUESTED','COUNTER_OFFER','ACCEPTED','PICKED_UP','PAID','REJECTED','CANCELLED')
                  NOT NULL DEFAULT 'REQUESTED',
  offered_rate    DECIMAL(10,2) NOT NULL,        -- the dealer's rate when the request was made
  counter_rate    DECIMAL(10,2) NULL,            -- the dealer's ONE counter-offer
  agreed_rate     DECIMAL(10,2) NULL,            -- rate both sides accepted
  preferred_date  DATE NOT NULL,
  window_start    TIME NOT NULL,
  window_end      TIME NOT NULL,
  cancelled_from  VARCHAR(20) NULL,              -- status before cancellation (for completion %)
  cancel_note     VARCHAR(300) NULL,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  -- Equals listing_id while the request is accepted/picked up/paid, otherwise NULL.
  -- A UNIQUE index on it means ONE active request per listing, even if two dealers
  -- accept at the same moment (NULLs are allowed many times in a UNIQUE index).
  active_listing_id INT GENERATED ALWAYS AS
      (CASE WHEN status IN ('ACCEPTED','PICKED_UP','PAID') THEN listing_id ELSE NULL END) STORED,
  CONSTRAINT fk_r_listing FOREIGN KEY (listing_id) REFERENCES listings(listing_id),
  CONSTRAINT fk_r_dealer  FOREIGN KEY (dealer_id)  REFERENCES dealers(dealer_id),
  CONSTRAINT ck_r_offered CHECK (offered_rate > 0),
  CONSTRAINT ck_r_counter CHECK (counter_rate IS NULL OR counter_rate > 0),
  CONSTRAINT ck_r_window  CHECK (window_end > window_start),
  UNIQUE KEY uq_r_listing_dealer (listing_id, dealer_id),   -- one request per dealer per listing
  UNIQUE KEY uq_r_one_active (active_listing_id),
  KEY ix_r_dealer_status (dealer_id, status)                -- [IDX-4] a dealer's incoming requests
) ENGINE=InnoDB;

-- 9. weight_records: estimated vs actual weight at pickup ---------------------
CREATE TABLE weight_records (
  weight_id        INT AUTO_INCREMENT PRIMARY KEY,
  request_id       INT NOT NULL UNIQUE,
  estimated_kg     DECIMAL(8,2) NOT NULL,
  actual_kg        DECIMAL(8,2) NOT NULL,
  difference_pct   DECIMAL(7,2) NOT NULL,
  is_mismatch      TINYINT(1) NOT NULL,
  seller_response  ENUM('AGREE','DISAGREE') NULL,   -- the weight confirmation field
  recorded_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  responded_at     DATETIME NULL,
  CONSTRAINT fk_w_request FOREIGN KEY (request_id) REFERENCES requests(request_id),
  CONSTRAINT ck_w_actual  CHECK (actual_kg > 0 AND estimated_kg > 0)
) ENGINE=InnoDB;

-- 10. payments: a payment is RECORDED here, never processed -------------------
CREATE TABLE payments (
  payment_id       INT AUTO_INCREMENT PRIMARY KEY,
  request_id       INT NOT NULL UNIQUE,
  final_weight_kg  DECIMAL(8,2) NOT NULL,
  rate_per_kg      DECIMAL(10,2) NOT NULL,
  amount           DECIMAL(12,2) NOT NULL,
  recorded_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_p_request FOREIGN KEY (request_id) REFERENCES requests(request_id),
  CONSTRAINT ck_p_amount  CHECK (amount > 0 AND final_weight_kg > 0 AND rate_per_kg > 0)
) ENGINE=InnoDB;

-- 11. ratings: the seller rates the dealer after payment ----------------------
CREATE TABLE ratings (
  rating_id   INT AUTO_INCREMENT PRIMARY KEY,
  request_id  INT NOT NULL UNIQUE,                  -- one rating per request
  dealer_id   INT NOT NULL,
  seller_id   INT NOT NULL,
  stars       TINYINT NOT NULL,
  review      VARCHAR(300),
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_ra_request FOREIGN KEY (request_id) REFERENCES requests(request_id),
  CONSTRAINT fk_ra_dealer  FOREIGN KEY (dealer_id)  REFERENCES dealers(dealer_id),
  CONSTRAINT fk_ra_seller  FOREIGN KEY (seller_id)  REFERENCES users(user_id),
  CONSTRAINT ck_ra_stars   CHECK (stars BETWEEN 1 AND 5),
  KEY ix_ra_dealer (dealer_id)
) ENGINE=InnoDB;

-- 12. ranking_weights: the two weight profiles, editable by the administrator -
CREATE TABLE ranking_weights (
  weight_id     INT AUTO_INCREMENT PRIMARY KEY,
  profile_name  VARCHAR(30) NOT NULL,
  factor        ENUM('price','availability','reliability','distance') NOT NULL,
  weight        DECIMAL(5,2) NOT NULL,
  UNIQUE KEY uq_rw (profile_name, factor),
  CONSTRAINT ck_rw_weight CHECK (weight BETWEEN 0 AND 100)
) ENGINE=InnoDB;

-- 13. mismatch_reviews: the administrator's decision on a flagged weight -------
CREATE TABLE mismatch_reviews (
  review_id    INT AUTO_INCREMENT PRIMARY KEY,
  request_id   INT NOT NULL UNIQUE,
  reason       ENUM('SELLER_DISAGREED','ABOVE_LIMIT') NOT NULL,
  decision     ENUM('APPROVE_DEALER_WEIGHT','CANCEL_PICKUP') NULL,
  admin_id     INT NULL,
  note         VARCHAR(300) NULL,
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  decided_at   DATETIME NULL,
  CONSTRAINT fk_m_request FOREIGN KEY (request_id) REFERENCES requests(request_id),
  CONSTRAINT fk_m_admin   FOREIGN KEY (admin_id)   REFERENCES users(user_id),
  -- cancelling a pickup needs a written note
  CONSTRAINT ck_m_note CHECK (decision IS NULL OR decision <> 'CANCEL_PICKUP' OR note IS NOT NULL)
) ENGINE=InnoDB;

-- 14. audit_log: who did what, and when --------------------------------------
CREATE TABLE audit_log (
  log_id      BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id     INT NULL,
  action      VARCHAR(60) NOT NULL,
  entity      VARCHAR(30) NOT NULL,
  entity_id   INT NULL,
  details     VARCHAR(500) NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY ix_audit_entity (entity, entity_id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- Starting data: the five categories and the two ranking profiles (FIXED decisions)
-- ---------------------------------------------------------------------------
INSERT INTO categories (name, verified_only) VALUES
  ('metal',0), ('wood',0), ('e-waste',1), ('glass',0), ('plastic',0);

INSERT INTO ranking_weights (profile_name, factor, weight) VALUES
  ('best_price','price',40), ('best_price','availability',25),
  ('best_price','reliability',20), ('best_price','distance',15),
  ('nearest_trusted','price',20), ('nearest_trusted','availability',15),
  ('nearest_trusted','reliability',30), ('nearest_trusted','distance',35);
