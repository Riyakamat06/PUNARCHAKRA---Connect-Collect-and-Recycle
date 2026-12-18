"""
db_setup.py  -  create the database from db/schema.sql using Python.

WHY
    So that you do not need the `mysql` command-line program. This reads
    db/schema.sql and runs it statement by statement.

RUN (from the backend folder):
    python -m app.db_setup                 -> creates the database "punarchakra"
    python -m app.db_setup my_test_db      -> creates a database with another name

    WARNING: the script DROPS the old tables of that database first, so all
    data in them is deleted. Never run it on a database that holds real data.

It connects to the MySQL SERVER (no database selected) using the same
DATABASE_URL variable, ignoring the database name at the end of it.
"""

import os
import re
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from .db import DEFAULT_URL

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "db" / "schema.sql"


def split_statements(sql: str, db_name: str = "punarchakra"):
    """Turn the schema file into a list of single SQL statements.

    Comments (-- ...) are removed first because they may contain semicolons.
    """
    if db_name != "punarchakra":
        sql = sql.replace("punarchakra", db_name)
    no_comments = "\n".join(re.sub(r"--.*$", "", line) for line in sql.splitlines())
    return [s.strip() for s in no_comments.split(";") if s.strip()]


def run_schema(db_name: str = "punarchakra", url: str = None):
    """Create (or re-create) the database db_name. Returns the number of statements run."""
    base = make_url(url or os.getenv("DATABASE_URL", DEFAULT_URL)).set(database="")
    engine = create_engine(base, future=True)
    statements = split_statements(SCHEMA_PATH.read_text(encoding="utf-8"), db_name)
    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))
    engine.dispose()
    return len(statements)


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "punarchakra"
    count = run_schema(name)
    print(f"Database '{name}' created: {count} statements run.")