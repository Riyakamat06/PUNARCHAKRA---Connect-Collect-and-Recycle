-- additions.sql: changes agreed on 20 Dec (chat, payment reference, cancel note, 1000 kg).
-- STAND-IN written by the lead while Ananya finishes her own version; hers replaces this file.
USE punarchakra;

ALTER TABLE listings DROP CONSTRAINT ck_listings_weight;
ALTER TABLE listings ADD CONSTRAINT ck_listings_weight CHECK (est_weight_kg > 0 AND est_weight_kg <= 1000);

ALTER TABLE requests ADD COLUMN cancel_note VARCHAR(300) NULL, ADD COLUMN cancelled_from VARCHAR(14) NULL;

ALTER TABLE payments ADD COLUMN reference VARCHAR(60) NULL;
ALTER TABLE payments ADD CONSTRAINT ck_payments_method CHECK (method IN ('CASH','UPI','BANK_TRANSFER'));
ALTER TABLE payments ADD CONSTRAINT ck_payments_reference CHECK (method = 'CASH' OR (reference IS NOT NULL AND CHAR_LENGTH(TRIM(reference)) > 0));

CREATE TABLE request_messages (
    message_id    BIGINT AUTO_INCREMENT PRIMARY KEY,
    request_id    INT           NOT NULL,
    sender_id     INT           NOT NULL,
    kind          VARCHAR(7)    NOT NULL,
    body          VARCHAR(500)  NULL,
    amount_per_kg DECIMAL(10,2) NULL,
    created_at    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_msg_request FOREIGN KEY (request_id) REFERENCES requests(request_id),
    CONSTRAINT fk_msg_sender  FOREIGN KEY (sender_id)  REFERENCES users(user_id),
    CONSTRAINT ck_msg_kind    CHECK (kind IN ('TEXT','COUNTER')),
    CONSTRAINT ck_msg_counter CHECK (kind <> 'COUNTER' OR amount_per_kg > 0),
    CONSTRAINT ck_msg_text    CHECK (kind <> 'TEXT' OR (body IS NOT NULL AND CHAR_LENGTH(TRIM(body)) > 0))
) ENGINE=InnoDB;
CREATE INDEX idx_msg_request_time ON request_messages (request_id, created_at);

DELIMITER $$
CREATE TRIGGER trg_messages_insert BEFORE INSERT ON request_messages
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(14);
    DECLARE v_seller INT;
    DECLARE v_dealer_user INT;
    SELECT r.status, l.seller_id, d.user_id INTO v_status, v_seller, v_dealer_user
      FROM requests r JOIN listings l ON l.listing_id = r.listing_id
      JOIN dealers d ON d.dealer_id = r.dealer_id WHERE r.request_id = NEW.request_id;
    IF NEW.sender_id NOT IN (v_seller, v_dealer_user) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Message refused: only the seller or the dealer of this request can write';
    END IF;
    IF v_status IN ('REJECTED','CANCELLED') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Message refused: this request is closed';
    END IF;
END$$
DELIMITER ;
