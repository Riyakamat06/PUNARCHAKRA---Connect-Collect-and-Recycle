-- =====================================================================
-- Punarchakra - seed_dummy_data.sql
-- Small test data set: 1 admin, 3 sellers, 10 dealers, 3 listings.
-- (The big 50 / 100 / 1,000 / 10,000 dealer sets for timing need a
--  generator script; that is a separate step.)
-- Run AFTER schema.sql, triggers.sql and indexes.sql.
-- Password hashes are fake placeholders; the backend makes the real ones.
-- =====================================================================
USE punarchakra;

-- categories (ids 1..5) -------------------------------------------------
INSERT INTO categories (name, requires_verified_dealer) VALUES
 ('Metal', FALSE), ('Wood', FALSE), ('E-waste', TRUE), ('Glass', FALSE), ('Plastic', FALSE);

-- users: 1 admin, 2-4 sellers, 5-14 dealers -------------------------------
INSERT INTO users (name, email, phone, password_hash, role) VALUES
 ('Admin One',      'admin@punarchakra.test', '9000000001', 'DUMMY_HASH', 'ADMIN'),
 ('Seller Asha',    'asha@test.com',          '9000000002', 'DUMMY_HASH', 'SELLER'),
 ('Seller Bharat',  'bharat@test.com',        '9000000003', 'DUMMY_HASH', 'SELLER'),
 ('Seller Chitra',  'chitra@test.com',        '9000000004', 'DUMMY_HASH', 'SELLER'),
 ('Dealer Kumar',   'kumar@test.com',         '9100000001', 'DUMMY_HASH', 'DEALER'),
 ('Dealer Lakshmi', 'lakshmi@test.com',       '9100000002', 'DUMMY_HASH', 'DEALER'),
 ('Dealer Mahesh',  'mahesh@test.com',        '9100000003', 'DUMMY_HASH', 'DEALER'),
 ('Dealer Nagaraj', 'nagaraj@test.com',       '9100000004', 'DUMMY_HASH', 'DEALER'),
 ('Dealer Omkar',   'omkar@test.com',         '9100000005', 'DUMMY_HASH', 'DEALER'),
 ('Dealer Pooja',   'pooja@test.com',         '9100000006', 'DUMMY_HASH', 'DEALER'),
 ('Dealer Qadir',   'qadir@test.com',         '9100000007', 'DUMMY_HASH', 'DEALER'),
 ('Dealer Ramesh',  'ramesh@test.com',        '9100000008', 'DUMMY_HASH', 'DEALER'),
 ('Dealer Suresh',  'suresh@test.com',        '9100000009', 'DUMMY_HASH', 'DEALER'),
 ('Dealer Tara',    'tara@test.com',          '9100000010', 'DUMMY_HASH', 'DEALER');

-- dealers (ids 1..10), around Hubballi. Verified: 1,2,3,5,7,8 -------------
-- Dealer 6 works Mon-Fri only, dealer 9 only Sat-Sun, dealer 10 is inactive.
INSERT INTO dealers
 (user_id, business_name, latitude, longitude, service_radius_km, daily_capacity_kg,
  available_days, is_verified, verified_by, verified_at, is_active) VALUES
 (5,  'Kumar Metals',         15.3647, 75.1240, 15, 1000, 'MON,TUE,WED,THU,FRI,SAT,SUN', TRUE,  1, NOW(), TRUE),
 (6,  'Lakshmi Recyclers',    15.3500, 75.1400, 12,  600, 'MON,TUE,WED,THU,FRI,SAT,SUN', TRUE,  1, NOW(), TRUE),
 (7,  'Mahesh Scrap Mart',    15.3800, 75.1000, 20, 2000, 'MON,TUE,WED,THU,FRI,SAT',     TRUE,  1, NOW(), TRUE),
 (8,  'Nagaraj Traders',      15.3300, 75.1100,  8,  300, 'MON,TUE,WED,THU,FRI,SAT,SUN', FALSE, NULL, NULL, TRUE),
 (9,  'Omkar E-Cycle',        15.4000, 75.1500, 25,  800, 'MON,TUE,WED,THU,FRI,SAT,SUN', TRUE,  1, NOW(), TRUE),
 (10, 'Pooja Glass and Metal',15.3900, 75.1300, 10,  500, 'MON,TUE,WED,THU,FRI',         FALSE, NULL, NULL, TRUE),
 (11, 'Qadir Plastics',       15.3600, 75.0900, 18, 1500, 'MON,TUE,WED,THU,FRI,SAT,SUN', TRUE,  1, NOW(), TRUE),
 (12, 'Ramesh Wood Works',    15.3700, 75.1600, 14,  700, 'MON,TUE,WED,THU,FRI,SAT,SUN', TRUE,  1, NOW(), TRUE),
 (13, 'Suresh Scrap',         15.3550, 75.1250, 10,  400, 'SAT,SUN',                     FALSE, NULL, NULL, TRUE),
 (14, 'Tara Recycling',       15.3450, 75.1350, 10,  400, 'MON,TUE,WED,THU,FRI,SAT,SUN', FALSE, NULL, NULL, FALSE);

-- dealer_materials (category 1 Metal, 2 Wood, 3 E-waste, 4 Glass, 5 Plastic)
INSERT INTO dealer_materials (dealer_id, category_id) VALUES
 (1,1),(1,3),
 (2,1),(2,4),(2,5),
 (3,1),(3,2),(3,3),(3,5),
 (4,1),(4,5),
 (5,3),
 (6,1),(6,4),
 (7,5),(7,4),(7,1),
 (8,2),(8,1),
 (9,1),
 (10,1);

-- dealer_rates: one price per accepted material --------------------------
INSERT INTO dealer_rates (dealer_id, category_id, price_per_kg) VALUES
 (1,1,34.00),(1,3,60.00),
 (2,1,32.00),(2,4,6.00),(2,5,12.00),
 (3,1,36.00),(3,2,8.00),(3,3,65.00),(3,5,14.00),
 (4,1,30.00),(4,5,11.00),
 (5,3,70.00),
 (6,1,31.00),(6,4,7.00),
 (7,5,15.00),(7,4,5.50),(7,1,33.00),
 (8,2,9.00),(8,1,29.00),
 (9,1,35.00),
 (10,1,28.00);

-- ranking weights: 4 factors x 2 profiles (each profile adds up to 1.000) --
INSERT INTO ranking_weights (profile_name, factor_name, weight, updated_by) VALUES
 ('BEST_PRICE',      'price',        0.400, 1),
 ('BEST_PRICE',      'availability', 0.250, 1),
 ('BEST_PRICE',      'reliability',  0.200, 1),
 ('BEST_PRICE',      'distance',     0.150, 1),
 ('NEAREST_TRUSTED', 'price',        0.200, 1),
 ('NEAREST_TRUSTED', 'availability', 0.150, 1),
 ('NEAREST_TRUSTED', 'reliability',  0.300, 1),
 ('NEAREST_TRUSTED', 'distance',     0.350, 1);

-- listings with photos ----------------------------------------------------
INSERT INTO listings (seller_id, category_id, est_weight_kg, latitude, longitude, dup_key) VALUES
 (2, 1, 40.00, 15.3640, 75.1235, '2|1|15.364|75.124|40'),
 (3, 3, 12.50, 15.3750, 75.1100, '3|3|15.375|75.110|12'),
 (4, 5, 80.00, 15.3600, 75.1000, '4|5|15.360|75.100|80');

INSERT INTO listing_photos (listing_id, photo_path, sort_order) VALUES
 (1, 'uploads/listing1_a.jpg', 1), (1, 'uploads/listing1_b.jpg', 2),
 (2, 'uploads/listing2_a.jpg', 1),
 (3, 'uploads/listing3_a.jpg', 1), (3, 'uploads/listing3_b.jpg', 2), (3, 'uploads/listing3_c.jpg', 3);
