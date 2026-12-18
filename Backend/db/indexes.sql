-- =====================================================================
-- Punarchakra - indexes.sql   (non-unique indexes; run AFTER schema.sql)
-- The UNIQUE indexes already come from the UNIQUE constraints in schema.sql.
-- =====================================================================
USE punarchakra;

-- Search: bounding-box prefilter on dealer location
CREATE INDEX idx_dealers_lat_lon        ON dealers (latitude, longitude);

-- Search: which dealers accept a category (primary key covers dealer -> category)
CREATE INDEX idx_dm_category_dealer     ON dealer_materials (category_id, dealer_id);

-- Ranking: price lookup per category
CREATE INDEX idx_rates_cat_price        ON dealer_rates (category_id, price_per_kg);

-- Seller's own listings and history
CREATE INDEX idx_listings_seller_status ON listings (seller_id, status, created_at);

-- Duplicate listing detection
CREATE INDEX idx_listings_dup_key       ON listings (dup_key);

-- Dealer inbox of requests by status; seller's requests per listing/status
CREATE INDEX idx_requests_dealer_status ON requests (dealer_id, status);
CREATE INDEX idx_requests_listing_status ON requests (listing_id, status);

-- Admin queue of weight mismatches to review
CREATE INDEX idx_weight_needs_review    ON weight_records (needs_review, weight_id);

-- Average rating of a dealer (reliability score)
CREATE INDEX idx_ratings_dealer         ON ratings (dealer_id);

-- History of one record in time order
CREATE INDEX idx_audit_entity_time      ON audit_log (entity_type, entity_id, created_at);
