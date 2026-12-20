-- =====================================================================
-- Punarchakra - triggers.sql
-- Business rules that a plain CHECK cannot express. Run AFTER schema.sql.
-- =====================================================================
USE punarchakra;

DELIMITER $$

-- audit_log is append-only ---------------------------------------------
CREATE TRIGGER trg_audit_no_update BEFORE UPDATE ON audit_log
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'audit_log is append-only: UPDATE not allowed';
END$$

CREATE TRIGGER trg_audit_no_delete BEFORE DELETE ON audit_log
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'audit_log is append-only: DELETE not allowed';
END$$

-- Role rules --------------------------------------------------------------
CREATE TRIGGER trg_dealers_roles BEFORE INSERT ON dealers
FOR EACH ROW
BEGIN
    IF (SELECT role FROM users WHERE user_id = NEW.user_id) <> 'DEALER' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A dealer profile must belong to a DEALER user';
    END IF;
    IF NEW.verified_by IS NOT NULL
       AND (SELECT role FROM users WHERE user_id = NEW.verified_by) <> 'ADMIN' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'verified_by must be an ADMIN user';
    END IF;
END$$

CREATE TRIGGER trg_dealers_verifier_upd BEFORE UPDATE ON dealers
FOR EACH ROW
BEGIN
    IF NEW.verified_by IS NOT NULL
       AND (SELECT role FROM users WHERE user_id = NEW.verified_by) <> 'ADMIN' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'verified_by must be an ADMIN user';
    END IF;
END$$

CREATE TRIGGER trg_listings_seller BEFORE INSERT ON listings
FOR EACH ROW
BEGIN
    IF (SELECT role FROM users WHERE user_id = NEW.seller_id) <> 'SELLER' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A listing must belong to a SELLER user';
    END IF;
END$$

-- A new request must follow the hard-filter rules --------------------------
CREATE TRIGGER trg_requests_insert BEFORE INSERT ON requests
FOR EACH ROW
BEGIN
    DECLARE v_cat INT;
    DECLARE v_listing_status VARCHAR(10);
    DECLARE v_rate DECIMAL(10,2);
    DECLARE v_need_verified BOOLEAN;
    DECLARE v_dealer_active BOOLEAN;
    DECLARE v_dealer_verified BOOLEAN;

    SELECT category_id, status INTO v_cat, v_listing_status
      FROM listings WHERE listing_id = NEW.listing_id;

    IF v_listing_status <> 'OPEN' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request refused: listing is not OPEN';
    END IF;

    IF (SELECT COUNT(*) FROM listing_photos WHERE listing_id = NEW.listing_id) < 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request refused: listing needs at least 1 photo';
    END IF;

    SELECT is_active, is_verified INTO v_dealer_active, v_dealer_verified
      FROM dealers WHERE dealer_id = NEW.dealer_id;
    IF v_dealer_active = FALSE THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request refused: dealer is not active';
    END IF;

    SELECT price_per_kg INTO v_rate FROM dealer_rates
     WHERE dealer_id = NEW.dealer_id AND category_id = v_cat;
    IF v_rate IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request refused: dealer does not accept this material';
    END IF;
    IF NEW.price_at_request <> v_rate THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request refused: price_at_request is not the dealer current rate';
    END IF;

    SELECT requires_verified_dealer INTO v_need_verified FROM categories WHERE category_id = v_cat;
    IF v_need_verified = TRUE AND v_dealer_verified = FALSE THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request refused: this material needs a verified dealer';
    END IF;
END$$

-- Allowed status changes, one counter-offer only --------------------------
CREATE TRIGGER trg_requests_update BEFORE UPDATE ON requests
FOR EACH ROW
BEGIN
    IF OLD.status <> NEW.status THEN
        IF NOT (
               (OLD.status = 'REQUESTED'     AND NEW.status IN ('ACCEPTED','REJECTED','COUNTER_OFFER','CANCELLED'))
            OR (OLD.status = 'COUNTER_OFFER' AND NEW.status IN ('ACCEPTED','REJECTED','CANCELLED'))
            OR (OLD.status = 'ACCEPTED'      AND NEW.status IN ('PICKED_UP','CANCELLED'))
            OR (OLD.status = 'PICKED_UP'     AND NEW.status IN ('PAID','CANCELLED')) ) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Illegal request status change';
        END IF;
        IF NEW.status = 'PAID'
           AND NOT EXISTS (SELECT 1 FROM payments WHERE request_id = NEW.request_id) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot mark PAID: no payment recorded';
        END IF;
    END IF;
    IF OLD.counter_price_per_kg IS NOT NULL AND NOT (NEW.counter_price_per_kg <=> OLD.counter_price_per_kg) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only one counter-offer round is allowed';
    END IF;
    IF OLD.agreed_price_per_kg IS NOT NULL AND NOT (NEW.agreed_price_per_kg <=> OLD.agreed_price_per_kg) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Agreed price cannot be changed';
    END IF;
END$$

-- Weight can be recorded only after pickup, and must match the listing ----
CREATE TRIGGER trg_weight_insert BEFORE INSERT ON weight_records
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(14);
    DECLARE v_est DECIMAL(10,2);
    SELECT r.status, l.est_weight_kg INTO v_status, v_est
      FROM requests r JOIN listings l ON l.listing_id = r.listing_id
     WHERE r.request_id = NEW.request_id;
    IF v_status <> 'PICKED_UP' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Weight refused: request is not PICKED_UP';
    END IF;
    IF NEW.estimated_weight_kg <> v_est THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Weight refused: estimated weight must equal the listing weight';
    END IF;
END$$

-- Admin review: ADMIN only, and only for a weight that needs review -------
CREATE TRIGGER trg_review_insert BEFORE INSERT ON mismatch_reviews
FOR EACH ROW
BEGIN
    IF (SELECT role FROM users WHERE user_id = NEW.reviewed_by) <> 'ADMIN' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only an ADMIN can review a weight mismatch';
    END IF;
    IF (SELECT needs_review FROM weight_records WHERE weight_id = NEW.weight_id) <> 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This weight record does not need review';
    END IF;
END$$

-- Payment: pickup done, seller confirmed, mismatch approved,
--          amount = actual weight x agreed rate ---------------------------
CREATE TRIGGER trg_payments_insert BEFORE INSERT ON payments
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(14);
    DECLARE v_agreed DECIMAL(10,2);
    DECLARE v_weight_id INT;
    DECLARE v_actual DECIMAL(10,2);
    DECLARE v_decision VARCHAR(8);
    DECLARE v_review TINYINT;

    SELECT status, agreed_price_per_kg INTO v_status, v_agreed
      FROM requests WHERE request_id = NEW.request_id;
    IF v_status <> 'PICKED_UP' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payment refused: request is not PICKED_UP';
    END IF;

    SELECT weight_id, actual_weight_kg, seller_decision, needs_review
      INTO v_weight_id, v_actual, v_decision, v_review
      FROM weight_records WHERE request_id = NEW.request_id;
    IF v_weight_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payment refused: no weight recorded';
    END IF;
    IF v_decision IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payment refused: seller has not confirmed the weight';
    END IF;
    IF v_review = 1 AND NOT EXISTS
       (SELECT 1 FROM mismatch_reviews WHERE weight_id = v_weight_id AND decision = 'APPROVED') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payment refused: weight mismatch not approved by admin';
    END IF;
    IF NEW.amount <> ROUND(v_actual * v_agreed, 2) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payment refused: amount must equal final weight x agreed rate';
    END IF;
END$$

-- Rating: only for a PAID request, by the right seller for the right dealer
CREATE TRIGGER trg_ratings_insert BEFORE INSERT ON ratings
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(14);
    DECLARE v_dealer INT;
    DECLARE v_seller INT;
    SELECT r.status, r.dealer_id, l.seller_id INTO v_status, v_dealer, v_seller
      FROM requests r JOIN listings l ON l.listing_id = r.listing_id
     WHERE r.request_id = NEW.request_id;
    IF v_status <> 'PAID' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Rating refused: request is not PAID';
    END IF;
    IF v_dealer <> NEW.dealer_id OR v_seller <> NEW.seller_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Rating refused: dealer/seller do not match the request';
    END IF;
END$$

CREATE TRIGGER trg_messages_insert BEFORE INSERT ON request_messages
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(14);
    DECLARE v_seller INT;
    DECLARE v_dealer_user INT;
    SELECT r.status, l.seller_id, d.user_id INTO v_status, v_seller, v_dealer_user
      FROM requests r
      JOIN listings l ON l.listing_id = r.listing_id
      JOIN dealers  d ON d.dealer_id  = r.dealer_id
     WHERE r.request_id = NEW.request_id;
    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Message refused: request not found';
    END IF;
    IF NEW.sender_id <> v_seller AND NEW.sender_id <> v_dealer_user THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Message refused: only the seller or the dealer of this request can post';
    END IF;
    IF v_status IN ('REJECTED','CANCELLED') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Message refused: this request is closed';
    END IF;
END$$

DELIMITER ;