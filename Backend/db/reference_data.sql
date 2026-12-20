-- reference_data.sql (API layer): the rows the application needs to work.
-- Five categories and the two ranking-weight profiles. Safe to run again.
-- (No users, dealers or listings: those are created through the API.)
USE punarchakra;

INSERT IGNORE INTO categories (name, requires_verified_dealer) VALUES
 ('Metal', FALSE), ('Wood', FALSE), ('E-waste', TRUE), ('Glass', FALSE), ('Plastic', FALSE);

INSERT IGNORE INTO ranking_weights (profile_name, factor_name, weight) VALUES
 ('BEST_PRICE',      'price',        0.400),
 ('BEST_PRICE',      'availability', 0.250),
 ('BEST_PRICE',      'reliability',  0.200),
 ('BEST_PRICE',      'distance',     0.150),
 ('NEAREST_TRUSTED', 'price',        0.200),
 ('NEAREST_TRUSTED', 'availability', 0.150),
 ('NEAREST_TRUSTED', 'reliability',  0.300),
 ('NEAREST_TRUSTED', 'distance',     0.350);
