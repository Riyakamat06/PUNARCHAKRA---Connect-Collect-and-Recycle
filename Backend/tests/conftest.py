"""
conftest.py  -  shared test set-up (pytest reads this file automatically).

THE DATABASE TESTS NEED A REAL MySQL
    The API tests (test_api_*.py, test_database.py) run against a real MySQL (or
    MariaDB) database called  punarchakra_test  which is created fresh for every
    test, so a test can never be affected by another one and your real data is
    never touched.

    Where is MySQL?   the environment variable TEST_DATABASE_SERVER, default
        mysql+pymysql://root:@localhost:3306
    (user, password, host, port; NO database name at the end).

    If no MySQL can be reached, these tests are SKIPPED (shown as "s"), not failed,
    so the pure-logic tests still run on any computer.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

TEST_DB = "punarchakra_test"
SERVER_URL = os.getenv("TEST_DATABASE_SERVER", "mysql+pymysql://root:@localhost:3306")


def _server_available():
    try:
        engine = create_engine(SERVER_URL, future=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return True
    except Exception:
        return False


DB_AVAILABLE = _server_available()


@pytest.fixture
def db():
    """A brand-new empty copy of the schema for ONE test. Skips if MySQL is not available."""
    if not DB_AVAILABLE:
        pytest.skip("No MySQL server reachable (set TEST_DATABASE_SERVER). Database tests skipped.")
    from app import db as db_module
    from app.db_setup import run_schema

    os.environ["DATABASE_URL"] = f"{SERVER_URL}/{TEST_DB}"
    # Ananya's repository reads the DB_* variables, so point them at the same test database.
    parts = make_url(SERVER_URL)
    os.environ.update(DB_HOST=parts.host or "localhost", DB_PORT=str(parts.port or 3306),
                      DB_USER=parts.username or "root", DB_PASSWORD=parts.password or "", DB_NAME=TEST_DB)
    os.environ["SECRET_KEY"] = "test-secret"
    db_module.reset_engine()
    run_schema(TEST_DB, url=SERVER_URL)
    yield db_module
    db_module.reset_engine()


@pytest.fixture
def client(db, tmp_path, monkeypatch):
    """A test client for the API, with uploads going to a temporary folder."""
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    import importlib
    from app.api import routes_listing
    importlib.reload(routes_listing)           # re-read UPLOAD_DIR
    from app.main import create_app
    return TestClient(create_app())
