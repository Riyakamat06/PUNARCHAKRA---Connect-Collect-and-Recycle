"""
security.py  -  passwords and login tokens (Engine 3: Interface and Access).

PASSWORDS
    A password is NEVER stored. We store a "hash": a one-way scramble made with
    PBKDF2 (a standard method that is deliberately slow, so guessing passwords
    is hard) plus a random "salt" (so two users with the same password get
    different hashes). Stored form:  pbkdf2$iterations$salt$hash

LOGIN TOKEN
    After login the API gives the user a token. The user sends it back with every
    call ("Authorization: Bearer <token>"). A token holds the user id, the role and
    an expiry time, and is signed with a secret key (HMAC-SHA256), so nobody can
    change the role inside it without breaking the signature.

SECRET KEY
    Read from the environment variable SECRET_KEY. The fallback below is only for
    local development; set a long random value before the real demo, and never
    commit it to GitHub.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from .errors import AuthError

ITERATIONS = 200_000
TOKEN_LIFETIME_SECONDS = 8 * 3600


def _secret() -> bytes:
    return os.getenv("SECRET_KEY", "dev-only-change-me").encode()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ITERATIONS)
    return f"pbkdf2${ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, expected = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations))
    except ValueError:
        return False
    return hmac.compare_digest(digest.hex(), expected)   # constant-time comparison


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def create_token(user_id: int, role: str, lifetime: int = TOKEN_LIFETIME_SECONDS) -> str:
    payload = _b64(json.dumps({"uid": user_id, "role": role,
                               "exp": int(time.time()) + lifetime}).encode())
    signature = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{signature}"


def read_token(token: str) -> dict:
    """Return the token's data, or raise AuthError if it is forged or expired."""
    try:
        payload, signature = token.split(".")
        expected = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError("bad signature")
        data = json.loads(_unb64(payload))
    except (ValueError, KeyError, json.JSONDecodeError):
        raise AuthError("Invalid login token.")
    if data["exp"] < time.time():
        raise AuthError("Your login has expired. Please log in again.")
    return data
