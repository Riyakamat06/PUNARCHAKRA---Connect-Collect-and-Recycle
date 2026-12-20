"""
db.py  -  the database connection (Engine 1: Data and Integrity).

HOW THE CONNECTION IS CHOSEN
    The address of the database is read from the environment variable
    DATABASE_URL. If it is not set, a local MySQL is assumed:

        mysql+pymysql://root:@localhost:3306/punarchakra
        (format: mysql+pymysql://USER:PASSWORD@HOST:PORT/DATABASE)

    Never write a real password in the code, because the code goes to GitHub.

ONE TRANSACTION PER REQUEST
    request_connection() gives each API call ONE connection inside ONE
    transaction. If the call finishes normally every change is saved (commit).
    If anything raises an error, every change of that call is undone (rollback),
    so the database never holds half of an action.
"""

import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

DEFAULT_URL = "mysql+pymysql://root:@localhost:3306/punarchakra"


def default_url() -> str:
    """DATABASE_URL if set; otherwise built from the same DB_* variables that
    Ananya's repository (app/repository/connection.py) reads, so ONE set of
    settings configures both: DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME."""
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    from sqlalchemy.engine import URL
    return URL.create("mysql+pymysql", username=os.getenv("DB_USER", "root"),
                      password=os.getenv("DB_PASSWORD", ""), host=os.getenv("DB_HOST", "localhost"),
                      port=int(os.getenv("DB_PORT", "3306")),
                      database=os.getenv("DB_NAME", "punarchakra")).render_as_string(hide_password=False)

_engine = None


def get_engine() -> Engine:
    """Create the engine on first use (so importing this file never connects)."""
    global _engine
    if _engine is None:
        _engine = create_engine(default_url(),
                                pool_pre_ping=True, future=True)
    return _engine


def reset_engine():
    """Forget the engine (tests use this to switch to the test database)."""
    global _engine
    if _engine is not None:
        _engine.dispose()
    _engine = None


@contextmanager
def request_connection():
    """A connection inside one transaction: commit on success, rollback on error."""
    with get_engine().begin() as conn:
        yield conn
