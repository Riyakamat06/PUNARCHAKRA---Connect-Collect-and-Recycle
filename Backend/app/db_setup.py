"""
db_setup.py  -  create the database from the SQL files in db/ using Python.

WHY
    So that you do not need the `mysql` command-line program. It reads the SQL
    files in this order and runs them statement by statement:

        schema.sql          Ananya: the 14 tables
        triggers.sql        Ananya: rules enforced by the database
        procedures.sql      Ananya: sp_accept_request
        indexes.sql         Ananya: the indexes
        api_extra.sql       API layer: listing details (search km, preferred date)
        reference_data.sql  API layer: five categories and the two ranking profiles

RUN (from the Backend folder):
    python -m app.db_setup                 -> creates the database "punarchakra"
    python -m app.db_setup my_test_db      -> creates a database with another name
    WARNING: schema.sql DROPS the old tables, so all data in them is deleted.
    Never run it on a database that holds data you want to keep.

It connects to the MySQL SERVER (no database selected). The server address comes
from DATABASE_URL, or from DB_HOST / DB_PORT / DB_USER / DB_PASSWORD.
"""
import re
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from .db import default_url

DB_DIR = Path(__file__).resolve().parent.parent / "db"
SQL_FILES = ["schema.sql", "triggers.sql", "procedures.sql", "indexes.sql",
             "api_extra.sql", "reference_data.sql"]
# additions.sql is NOT loaded here: it only upgrades an old database. A fresh load
# (schema.sql + triggers.sql) already contains everything it adds.


def split_statements(sql: str, db_name: str = "punarchakra"):
    """Turn one SQL file into single statements.

    Handles `-- comments` and the `DELIMITER $$ ... DELIMITER ;` lines that
    triggers and procedures use (a trigger body contains semicolons).
    """
    if db_name != "punarchakra":
        sql = sql.replace("punarchakra", db_name)
    statements, buffer, delimiter = [], [], ";"
    for raw in sql.splitlines():
        line = re.sub(r"--.*$", "", raw).rstrip()
        if line.strip().upper().startswith("DELIMITER "):
            delimiter = line.strip().split(None, 1)[1]
            continue
        if not line.strip():
            continue
        buffer.append(line)
        if line.endswith(delimiter):
            statement = "\n".join(buffer)[: -len(delimiter)].strip()
            if statement:
                statements.append(statement)
            buffer = []
    rest = "\n".join(buffer).strip()
    if rest:
        statements.append(rest)
    return statements


def run_schema(db_name: str = "punarchakra", url: str = None):
    """Create (or re-create) the database db_name. Returns the number of statements run."""
    base = make_url(url or default_url()).set(database="")
    engine = create_engine(base, future=True)
    count = 0
    with engine.begin() as conn:
        # listing_extras points at listings, so it must go before schema.sql drops the tables.
        conn.exec_driver_sql(f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
        conn.exec_driver_sql(f"DROP TABLE IF EXISTS `{db_name}`.listing_extras")
        for name in SQL_FILES:
            path = DB_DIR / name
            if not path.exists():
                continue
            for statement in split_statements(path.read_text(encoding="utf-8"), db_name):
                conn.exec_driver_sql(statement.replace("%", "%%"))
                count += 1
    engine.dispose()
    return count


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "punarchakra"
    print(f"Database '{name}' created: {run_schema(name)} statements run.")
