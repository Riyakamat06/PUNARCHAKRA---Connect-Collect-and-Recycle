"""Database connection settings and the transaction helper.

Settings come from environment variables (defaults in brackets):
    DB_HOST [localhost]  DB_PORT [3306]  DB_USER [root]
    DB_PASSWORD []       DB_NAME [punarchakra]
    DB_SOCKET (optional, only for special setups)
Never put the password in the code or in Git.
"""
import os
from contextlib import contextmanager

import mysql.connector

from .errors import DatabaseRuleError


def get_connection():
    if os.getenv("DB_SOCKET"):
        return mysql.connector.connect(
            unix_socket=os.environ["DB_SOCKET"],
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "punarchakra"),
        )
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "punarchakra"),
    )


@contextmanager
def transaction():
    """Open a connection, give a dict cursor, COMMIT on success, ROLLBACK on any error.
    A MySQL error becomes DatabaseRuleError(message). One connection per call is
    enough for this project; use a connection pool later if needed."""
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        yield cur
        conn.commit()
    except mysql.connector.Error as err:
        conn.rollback()
        raise DatabaseRuleError(err.msg, err.errno) from err
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()
        