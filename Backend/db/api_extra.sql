-- api_extra.sql (API layer): details of a listing that the seller types in but that
-- are not columns of the listings table: search distance, preferred pickup date, note.
-- One row per listing. Run after schema.sql.
USE punarchakra;

CREATE TABLE IF NOT EXISTS listing_extras (
    listing_id     INT          NOT NULL PRIMARY KEY,
    search_km      DECIMAL(6,2) NOT NULL,
    preferred_date DATE         NOT NULL,
    description    VARCHAR(300) NULL,
    CONSTRAINT fk_extras_listing FOREIGN KEY (listing_id) REFERENCES listings(listing_id),
    CONSTRAINT ck_extras_km CHECK (search_km >= 1 AND search_km <= 50)
) ENGINE=InnoDB;
