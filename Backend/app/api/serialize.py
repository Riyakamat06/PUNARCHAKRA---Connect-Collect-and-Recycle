"""
serialize.py  -  turn database rows into clean JSON-friendly dictionaries.

The database returns a few types that JSON cannot show nicely:
    TIME columns come back as a timedelta  -> shown as "09:00"
    DECIMAL columns                        -> shown as numbers
Secret fields (password hashes) are removed here, so they can never leak.
"""

from datetime import timedelta
from decimal import Decimal

HIDDEN = {"password_hash"}


def _value(value):
    if isinstance(value, timedelta):
        minutes = int(value.total_seconds() // 60)
        return f"{minutes // 60:02d}:{minutes % 60:02d}"
    if isinstance(value, Decimal):
        return float(value)
    return value


def clean(row):
    """One row (dict) -> dict. Accepts None."""
    if row is None:
        return None
    return {k: _value(v) for k, v in row.items() if k not in HIDDEN}


def clean_all(rows):
    return [clean(r) for r in rows]
