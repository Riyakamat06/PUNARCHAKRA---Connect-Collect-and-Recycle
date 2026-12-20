-- =====================================================================
-- additions.sql - upgrade an EXISTING database (old schema) to the new one.
-- A fresh load (schema.sql + triggers.sql) already contains all of this; run
-- this file ONLY on a database that was loaded before 20 Dec. Run it once.
-- Adds: listing weight 1-1000 kg, request_messages (chat), payments.reference
-- and method check, requests.cancel_note / cancelled_from, message trigger.
-- =====================================================================
USE punarchakra;

ALTER TABLE listings DROP CHECK ck_listings_weight;
ALTER TABLE listings ADD CONSTRAINT ck_listings_weight CHECK (est_weight_kg >= 1 AND est_weight_kg <= 1000);

ALTER TABLE requests
    ADD COLUMN cancel_note    VARCHAR(300) NULL AFTER window_end,
    ADD COLUMN cancelled_from VARCHAR(14)  NULL AFTER cancel_note;

ALTER TABLE payments
    ADD COLUMN reference VARCHAR(60) NULL AFTER method,
    ADD CONSTRAINT ck_payments_method CHECK (method IN ('CASH','UPI','BANK_TRANSFER')),
    ADD CONSTRAINT ck_payments_reference CHECK (method = 'CASH' OR (reference IS NOT NULL AND CHAR_LENGTH(TRIM(reference)) > 0));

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
) ENGINE=InnoDB;

DROP TRIGGER IF EXISTS trg_messages_insert;
DELIMITER $$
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