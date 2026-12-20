-- =====================================================================
-- Punarchakra - procedures.sql
-- sp_accept_request: the safe way to accept a request.
-- Run AFTER schema.sql and triggers.sql (before or after seed data).
--
-- Who calls it, and how:
--   * dealer accepts a new request  -> status REQUESTED     -> agreed price = price_at_request
--   * seller accepts a counter-offer-> status COUNTER_OFFER -> agreed price = counter price
--   CALL sp_accept_request(request_id, acting_user_id);
--
-- What it does in ONE transaction:
--   1. locks the listing row, then the request row (same order every time,
--      so two callers can never deadlock),
--   2. checks the caller is the right person and the listing is still OPEN,
--   3. marks this request ACCEPTED with the agreed price,
--   4. marks the listing ACCEPTED,
--   5. cancels the other pending requests for that listing (note, cancelled_from and
--      one audit_log row each),
--   6. writes an audit_log row for the accept.
-- If anything fails, everything is rolled back and an error message comes back.
-- =====================================================================
USE punarchakra;

DROP PROCEDURE IF EXISTS sp_accept_request;

DELIMITER $$

CREATE PROCEDURE sp_accept_request(IN p_request_id INT, IN p_actor_id INT)
BEGIN
    DECLARE v_listing_id     INT;
    DECLARE v_status         VARCHAR(14);
    DECLARE v_listing_status VARCHAR(10);
    DECLARE v_price_request  DECIMAL(10,2);
    DECLARE v_price_counter  DECIMAL(10,2);
    DECLARE v_dealer_user    INT;
    DECLARE v_seller_id      INT;
    DECLARE v_agreed         DECIMAL(10,2);

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    -- find the listing (plain read), then lock listing first, request second
    SELECT listing_id INTO v_listing_id FROM requests WHERE request_id = p_request_id;
    IF v_listing_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Accept refused: request not found';
    END IF;

    SELECT status, seller_id INTO v_listing_status, v_seller_id
      FROM listings WHERE listing_id = v_listing_id FOR UPDATE;

    SELECT r.status, r.price_at_request, r.counter_price_per_kg, d.user_id
      INTO v_status, v_price_request, v_price_counter, v_dealer_user
      FROM requests r JOIN dealers d ON d.dealer_id = r.dealer_id
     WHERE r.request_id = p_request_id FOR UPDATE;

    IF v_listing_status <> 'OPEN' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Accept refused: this listing already has an accepted dealer';
    END IF;

    IF v_status = 'REQUESTED' THEN
        IF p_actor_id <> v_dealer_user THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Accept refused: only the requested dealer can accept a new request';
        END IF;
        SET v_agreed = v_price_request;
    ELSEIF v_status = 'COUNTER_OFFER' THEN
        IF p_actor_id <> v_seller_id THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Accept refused: only the seller can accept a counter-offer';
        END IF;
        SET v_agreed = v_price_counter;
    ELSE
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Accept refused: request is not waiting for an answer';
    END IF;

    UPDATE requests SET status = 'ACCEPTED', agreed_price_per_kg = v_agreed
     WHERE request_id = p_request_id;

    UPDATE listings SET status = 'ACCEPTED' WHERE listing_id = v_listing_id;

    -- one audit row per auto-cancelled request, so its timeline shows "cancelled"
    INSERT INTO audit_log (actor_id, action, entity_type, entity_id, details)
    SELECT p_actor_id, 'REQUEST_CANCELLED', 'REQUEST', request_id,
           CONCAT('Auto-cancelled: another dealer was accepted (was ', status, ')')
      FROM requests
     WHERE listing_id = v_listing_id AND request_id <> p_request_id
       AND status IN ('REQUESTED','COUNTER_OFFER');

    -- cancelled_from must be set BEFORE status (MySQL assigns left to right)
    UPDATE requests SET cancelled_from = status,
                        cancel_note = 'Another dealer was accepted',
                        status = 'CANCELLED'
     WHERE listing_id = v_listing_id AND request_id <> p_request_id
       AND status IN ('REQUESTED','COUNTER_OFFER');

    INSERT INTO audit_log (actor_id, action, entity_type, entity_id, details)
    VALUES (p_actor_id, 'REQUEST_ACCEPTED', 'REQUEST', p_request_id,
            CONCAT('agreed price per kg = ', v_agreed));

    COMMIT;
END$$

DELIMITER ;