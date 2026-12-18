"""
deps.py  -  who is calling? (Engine 3: Interface and Access)

Every protected route asks for the logged-in user with
    user = Depends(current_user)                  any logged-in user
    user = Depends(require_role("SELLER"))        only that role

`user` is a small dictionary: {"uid": 7, "role": "SELLER"}.
A missing or broken token gives HTTP 401, the wrong role gives HTTP 403
(both in the standard Gate 2 error format).
"""

from typing import Optional

from fastapi import Header

from ..errors import AuthError, RoleNotAllowed
from ..security import read_token


def current_user(authorization: Optional[str] = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError("Please log in. Send the header: Authorization: Bearer <token>.")
    data = read_token(authorization.split(" ", 1)[1].strip())
    return {"uid": data["uid"], "role": data["role"]}


def require_role(*roles):
    """Build a dependency that allows only the given roles."""
    def checker(authorization: Optional[str] = Header(default=None)) -> dict:
        user = current_user(authorization)
        if user["role"] not in roles:
            raise RoleNotAllowed(f"This action is for: {', '.join(roles)}.", your_role=user["role"])
        return user
    return checker
