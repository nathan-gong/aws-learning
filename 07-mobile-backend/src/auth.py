"""Password hashing and access tokens, using only the Python standard library.

In a production service you'd normally use well-tested libraries (for example `PyJWT` for
tokens). This file builds both by hand so you can see how they work, and so the Lambda
needs no extra packages in its zip file.
"""

import base64
import functools
import hashlib
import hmac
import json
import secrets
import time

# ---------------------------------------------------------------------------
# Passwords
#
# Never store a password itself. Store a slow, salted hash:
# - "salted": a random value mixed in per user, so two users with the same password get
#   different hashes, and precomputed tables of common passwords are useless.
# - "slow": many iterations, so someone who steals the table can only try a few
#   guesses per second instead of billions.
# ---------------------------------------------------------------------------

PBKDF2_ITERATIONS = 600_000  # OWASP's recommendation for PBKDF2-HMAC-SHA256


def hash_password(password: str) -> str:
    """Return a string holding everything needed to check this password later."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS)
    # Format: algorithm$iterations$salt$hash. Storing the iteration count lets you raise
    # it later without breaking existing users.
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${_b64encode(salt)}${_b64encode(digest)}"


@functools.lru_cache(maxsize=1)
def _dummy_hash() -> str:
    # Computed on first use, then reused.
    return hash_password(secrets.token_urlsafe(16))


def verify_password(password: str, stored_hash: str | None) -> bool:
    """Check a password against a stored hash. Pass None when the user doesn't exist.

    For a missing user we still hash against a dummy value, so "no such user" takes as
    long as "wrong password". Otherwise response times would reveal which usernames exist.
    """
    user_exists = stored_hash is not None
    _, iterations, salt, expected = (stored_hash or _dummy_hash()).split("$")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), _b64decode(salt), int(iterations))
    # compare_digest takes the same time whether the first or last byte differs.
    return hmac.compare_digest(digest, _b64decode(expected)) and user_exists


# ---------------------------------------------------------------------------
# Access tokens (JWT, signed with HMAC-SHA256, "HS256")
#
# A JWT is three base64url parts joined by dots: header.payload.signature
# - header:    {"alg": "HS256", "typ": "JWT"}
# - payload:   the claims, e.g. who the user is and when the token expires
# - signature: HMAC of "header.payload" using a secret key only the server knows
# Anyone can read the payload (it's only encoded, not encrypted), so never put secrets
# in it. But nobody can change it without the key, because the signature would no
# longer match.
# ---------------------------------------------------------------------------


class InvalidToken(Exception):
    """The token is malformed, has a bad signature, or has expired."""


def create_token(claims: dict, key: bytes, ttl_seconds: int) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {**claims, "iat": now, "exp": now + ttl_seconds}
    signing_input = f"{_b64json(header)}.{_b64json(payload)}"
    signature = hmac.new(key, signing_input.encode(), hashlib.sha256).digest()
    return f"{signing_input}.{_b64encode(signature)}"


def verify_token(token: str, key: bytes) -> dict:
    """Return the token's claims, or raise InvalidToken."""
    parts = token.split(".")
    if len(parts) != 3:
        raise InvalidToken("token must have three parts")
    header_b64, payload_b64, signature_b64 = parts

    try:
        header = json.loads(_b64decode(header_b64))
        signature = _b64decode(signature_b64)
    except ValueError as err:  # Covers bad base64, bad UTF-8 and bad JSON.
        raise InvalidToken("token is not valid base64url JSON") from err

    # Only accept the algorithm we issue. Trusting the token's own "alg" is a classic
    # JWT vulnerability (for example "alg": "none" means "no signature").
    if not isinstance(header, dict) or header.get("alg") != "HS256":
        raise InvalidToken("unexpected algorithm")

    expected = hmac.new(key, f"{header_b64}.{payload_b64}".encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(signature, expected):
        raise InvalidToken("bad signature")

    # Only now, with the signature checked, is the payload trustworthy.
    try:
        payload = json.loads(_b64decode(payload_b64))
    except ValueError as err:
        raise InvalidToken("payload is not valid JSON") from err
    if not isinstance(payload, dict) or not isinstance(payload.get("exp"), int):
        raise InvalidToken("payload has no expiry")
    if payload["exp"] < time.time():
        raise InvalidToken("token expired")
    return payload


# ---------------------------------------------------------------------------
# base64url without padding, as JWTs use it
# ---------------------------------------------------------------------------


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _b64json(value: dict) -> str:
    return _b64encode(json.dumps(value, separators=(",", ":")).encode())
