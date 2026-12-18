"""
test_database.py  -  Engine 1 (Data and Integrity): the database defends itself.

Even if the API had a bug, the DATABASE must still refuse bad data. These tests
talk to the tables directly (no API) and check that each rule is enforced by the
schema: CHECK constraints, UNIQUE indexes and foreign keys. They also prove that
the six agreed indexes exist (Gate 2 B1).
"""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db import get_engine

SEED = """
INSERT INTO users (name,email,password_hash,role) VALUES
  ('S','s@x.in','h','SELLER'), ('D1','d1@x.in','h','DEALER'), ('D2','d2@x.in','h','DEALER');
INSERT INTO dealers (user_id,business_name,latitude,longitude,service_radius_km,capacity_kg)
  VALUES (2,'A',15.3,75.1,20,500), (3,'B',15.3,75.1,20,500);
INSERT INTO listings (seller_id,category_id,weight_kg,latitude,longitude,search_km,preferred_date)
  VALUES (1,1,100,15.36,75.12,10,'2030-01-01');
"""

REQUEST = ("INSERT INTO requests (listing_id,dealer_id,status,offered_rate,preferred_date,window_start,window_end) "
           "VALUES ({l},{d},'{s}',40,'2030-01-01','09:00','11:00')")


@pytest.fixture
def conn(db):
    with get_engine().begin() as c:
        for statement in SEED.split(";"):
            if statement.strip():
                c.execute(text(statement))
    with get_engine().connect() as c:
        yield c


def refused(conn, sql):
    """True if the database refuses this statement.

    A UNIQUE or foreign-key violation is reported as IntegrityError, a CHECK violation
    as OperationalError (it depends on the database version). Both are DBAPIError.
    """
    try:
        conn.execute(text(sql))
        return False
    except DBAPIError:
        return True
    finally:
        conn.rollback()


def test_there_are_exactly_fourteen_tables(conn):
    tables = {r[0] for r in conn.execute(text("SHOW TABLES"))}
    assert tables == {"users", "categories", "dealers", "dealer_materials", "dealer_rates", "listings",
                      "listing_photos", "requests", "weight_records", "payments", "ratings",
                      "ranking_weights", "mismatch_reviews", "audit_log"}


def test_the_six_agreed_indexes_exist(conn):
    def columns(table, key):
        rows = conn.execute(text(f"SHOW INDEX FROM {table} WHERE Key_name = '{key}'")).mappings().all()
        return [r["Column_name"] for r in sorted(rows, key=lambda r: r["Seq_in_index"])]
    assert columns("dealer_materials", "ix_dm_category_dealer") == ["category_id", "dealer_id"]   # IDX-1
    assert columns("dealer_rates", "ix_dr_latest") == ["dealer_id", "category_id", "effective_at"]  # IDX-2
    assert columns("dealers", "ix_dealers_location") == ["latitude", "longitude"]                  # IDX-3
    assert columns("requests", "ix_r_dealer_status") == ["dealer_id", "status"]                    # IDX-4
    assert columns("listings", "ix_l_seller_date") == ["seller_id", "created_at"]                  # IDX-5
    assert columns("users", "uq_users_email") == ["email"]                                         # IDX-6


def test_one_accepted_request_per_listing(conn):
    conn.execute(text(REQUEST.format(l=1, d=1, s="ACCEPTED")))
    conn.commit()
    assert refused(conn, REQUEST.format(l=1, d=2, s="ACCEPTED"))       # a second accepted one
    assert refused(conn, REQUEST.format(l=1, d=2, s="PAID"))           # or a paid one
    conn.execute(text(REQUEST.format(l=1, d=2, s="REQUESTED")))        # a waiting one is fine
    conn.commit()


def test_one_request_per_dealer_per_listing(conn):
    conn.execute(text(REQUEST.format(l=1, d=1, s="REQUESTED")))
    conn.commit()
    assert refused(conn, REQUEST.format(l=1, d=1, s="REQUESTED"))


def test_listing_and_photo_limits(conn):
    base = ("INSERT INTO listings (seller_id,category_id,weight_kg,latitude,longitude,search_km,preferred_date)"
            " VALUES (1,1,{w},15.36,75.12,{k},'2030-01-01')")
    assert refused(conn, base.format(w=1001, k=10))      # above 1000 kg
    assert refused(conn, base.format(w=0, k=10))
    assert refused(conn, base.format(w=50, k=51))        # search distance above 50 km
    for order in (1, 2, 3):
        conn.execute(text(f"INSERT INTO listing_photos (listing_id,file_path,sort_order) VALUES (1,'/uploads/{order}.jpg',{order})"))
    conn.commit()
    assert refused(conn, "INSERT INTO listing_photos (listing_id,file_path,sort_order) VALUES (1,'/uploads/4.jpg',4)")
    assert refused(conn, "INSERT INTO listing_photos (listing_id,file_path,sort_order) VALUES (1,'/uploads/x.jpg',3)")


def test_other_value_rules(conn):
    conn.execute(text(REQUEST.format(l=1, d=1, s="PAID")))
    conn.commit()
    assert refused(conn, "INSERT INTO ratings (request_id,dealer_id,seller_id,stars) VALUES (1,1,1,6)")
    assert refused(conn, "INSERT INTO dealer_rates (dealer_id,category_id,rate_per_kg) VALUES (1,1,0)")
    assert refused(conn, "INSERT INTO payments (request_id,final_weight_kg,rate_per_kg,amount) VALUES (1,10,40,0)")
    assert refused(conn, "INSERT INTO users (name,email,password_hash,role) VALUES ('x','s@x.in','h','SELLER')")  # same email
    assert refused(conn, "INSERT INTO mismatch_reviews (request_id,reason,decision) VALUES (1,'ABOVE_LIMIT','CANCEL_PICKUP')")  # no note
    assert refused(conn, "INSERT INTO dealers (user_id,business_name,latitude,longitude,service_radius_km,capacity_kg) VALUES (1,'Z',95,75,10,10)")


def test_starting_data_is_present(conn):
    names = [r[0] for r in conn.execute(text("SELECT name FROM categories ORDER BY category_id"))]
    assert names == ["metal", "wood", "e-waste", "glass", "plastic"]
    assert conn.execute(text("SELECT verified_only FROM categories WHERE name = 'e-waste'")).scalar() == 1
    sums = conn.execute(text("SELECT profile_name, SUM(weight) FROM ranking_weights GROUP BY profile_name")).all()
    assert {name: float(total) for name, total in sums} == {"best_price": 100.0, "nearest_trusted": 100.0}
