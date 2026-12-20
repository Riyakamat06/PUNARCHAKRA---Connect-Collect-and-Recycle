"""
test_database.py  -  the database as built from db/*.sql (Engine 1 + the API additions).

Needs a real MySQL or MariaDB (skipped when none is reachable).
Ananya's own repository tests are in app/repository/tests.
"""
from sqlalchemy import text

from app.db import request_connection


def _names(conn, sql):
    return {row[0] for row in conn.execute(text(sql))}


def test_all_tables_exist(db):
    with request_connection() as conn:
        tables = _names(conn, "SHOW TABLES")
    agreed = {"users", "categories", "dealers", "dealer_materials", "dealer_rates", "listings",
              "listing_photos", "requests", "weight_records", "payments", "ratings",
              "ranking_weights", "mismatch_reviews", "audit_log"}
    assert agreed <= tables                                    # Ananya's 14 tables
    assert {"request_messages", "listing_extras"} <= tables   # chat and listing details


def test_the_database_guards_exist(db):
    with request_connection() as conn:
        triggers = _names(conn, "SHOW TRIGGERS")
        procedures = _names(conn, "SELECT routine_name FROM information_schema.routines "
                                  "WHERE routine_schema = DATABASE()")
    assert {"trg_requests_update", "trg_payments_insert", "trg_weight_insert",
            "trg_messages_insert", "trg_audit_no_update", "trg_audit_no_delete"} <= triggers
    assert "sp_accept_request" in procedures


def test_starting_data_is_present(db):
    with request_connection() as conn:
        categories = _names(conn, "SELECT name FROM categories")
        weights = conn.execute(text("SELECT profile_name, ROUND(SUM(weight), 3) FROM ranking_weights "
                                    "GROUP BY profile_name")).all()
    assert categories == {"Metal", "Wood", "E-waste", "Glass", "Plastic"}
    assert sorted((p, float(w)) for p, w in weights) == [("BEST_PRICE", 1.0), ("NEAREST_TRUSTED", 1.0)]


def test_the_audit_log_cannot_be_changed(db):
    import pytest
    from sqlalchemy.exc import DBAPIError
    with request_connection() as conn:
        conn.execute(text("INSERT INTO users (name,email,password_hash,role) VALUES ('a','a@x.in','h','ADMIN')"))
        conn.execute(text("INSERT INTO audit_log (actor_id,action,entity_type,entity_id) "
                          "SELECT user_id,'X','USER',1 FROM users LIMIT 1"))
    with pytest.raises(DBAPIError):
        with request_connection() as conn:
            conn.execute(text("DELETE FROM audit_log"))


def test_weight_limit_is_1000_kg(db):
    import pytest
    from sqlalchemy.exc import DBAPIError
    with request_connection() as conn:
        conn.execute(text("INSERT INTO users (name,email,password_hash,role) VALUES ('s','s@x.in','h','SELLER')"))
        conn.execute(text("INSERT INTO listings (seller_id,category_id,est_weight_kg,latitude,longitude) "
                          "VALUES (1,1,1000,15,75)"))
    with pytest.raises(DBAPIError):
        with request_connection() as conn:
            conn.execute(text("INSERT INTO listings (seller_id,category_id,est_weight_kg,latitude,longitude) "
                              "VALUES (1,1,1001,15,75)"))
