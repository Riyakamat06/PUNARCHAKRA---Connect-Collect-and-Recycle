"""
create_admin.py  -  make the first administrator account.

Administrators cannot register through the API (that would let anyone become an
administrator), so the first one is made with this script.

RUN (from the backend folder):
    python -m scripts.create_admin admin@punarchakra.in "a-strong-password" "Admin Name"
"""

import sys

from sqlalchemy.exc import IntegrityError

from app import api_queries as repo
from app.db import request_connection
from app.security import hash_password

if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit('Usage: python -m scripts.create_admin EMAIL PASSWORD ["Full Name"]')
    email, password = sys.argv[1], sys.argv[2]
    name = sys.argv[3] if len(sys.argv) > 3 else "Administrator"
    if len(password) < 8:
        sys.exit("Password must have at least 8 characters.")
    try:
        with request_connection() as conn:
            user_id = repo.create_user(conn, name, email, hash_password(password), "ADMIN")
            repo.audit(conn, user_id, "CREATE_ADMIN", "user", user_id)
        print(f"Administrator created: {email} (user id {user_id})")
    except IntegrityError:
        sys.exit("That email is already registered.")
