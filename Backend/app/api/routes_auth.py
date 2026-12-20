"""
routes_auth.py  -  register, log in, and who am I (Engine 3: Interface and Access).

    POST /auth/register   create a seller or dealer account
    POST /auth/login      email + password -> a login token
    GET  /me              the logged-in user's own details
    GET  /categories      the active scrap categories (no login needed)
"""

from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError

from .. import api_queries as repo
from ..db import request_connection
from ..errors import AuthError, Conflict, InvalidRequest, NotFound
from ..security import create_token, hash_password, verify_password
from .deps import current_user
from .schemas import LoginIn, RegisterIn
from .serialize import clean, clean_all

router = APIRouter()

MIN_PASSWORD_LENGTH = 8


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn):
    if "@" not in body.email or len(body.email) > 150:
        raise InvalidRequest("Please enter a valid email address.")
    if len(body.password) < MIN_PASSWORD_LENGTH:
        raise InvalidRequest(f"Password must have at least {MIN_PASSWORD_LENGTH} characters.")
    with request_connection() as conn:
        try:
            user_id = repo.create_user(conn, body.name.strip(), body.email,
                                       hash_password(body.password), body.role, body.phone)
        except IntegrityError:
            raise Conflict("This email is already registered.")
        repo.audit(conn, user_id, "REGISTER", "user", user_id, body.role)
        return {"success": True, "user": clean(repo.get_user(conn, user_id))}


@router.post("/auth/login")
def login(body: LoginIn):
    with request_connection() as conn:
        user = repo.get_user_by_email(conn, body.email)
        # The same message for "no such email" and "wrong password", so an
        # attacker cannot find out which emails are registered.
        if not user or not user["is_active"] or not verify_password(body.password, user["password_hash"]):
            raise AuthError("Wrong email or password.")
        return {"success": True, "token": create_token(user["user_id"], user["role"]),
                "user": clean(user)}


@router.get("/auth/me")
@router.get("/me")
def me(user: dict = Depends(current_user)):
    with request_connection() as conn:
        row = repo.get_user(conn, user["uid"])
        if not row:
            raise NotFound("User not found.")
        body = clean(row)
        dealer = repo.get_dealer_by_user(conn, user["uid"]) if row["role"] == "DEALER" else None
        return {"success": True, "user": body, "dealer": clean(dealer)}


@router.get("/categories")
def categories():
    with request_connection() as conn:
        return {"success": True, "categories": clean_all(repo.list_categories(conn))}
