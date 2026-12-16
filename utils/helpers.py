"""
utils/helpers.py
-----------------
Small shared utilities: secure password hashing/verification, formatting
helpers, and a lightweight in-memory session object used by the UI layer
to pass the logged-in user between frames.
"""

import hashlib
import hmac
import os


# ---------------------------------------------------------------------------
# PASSWORD HASHING (PBKDF2-HMAC-SHA256 with per-user random salt)
# ---------------------------------------------------------------------------
_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    """Returns a string of the form: salt_hex$hash_hex"""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, hash_hex = stored_hash.split("$")
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except (ValueError, AttributeError):
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return hmac.compare_digest(dk, expected)


# ---------------------------------------------------------------------------
# FORMATTING HELPERS
# ---------------------------------------------------------------------------
def format_currency(amount) -> str:
    try:
        return f"Rs. {float(amount):,.0f}"
    except (TypeError, ValueError):
        return "Rs. 0"


def format_duration(days) -> str:
    try:
        days = int(days)
        return f"{days} Day{'s' if days != 1 else ''}"
    except (TypeError, ValueError):
        return "N/A"


def truncate(text: str, max_len: int = 90) -> str:
    text = text or ""
    return text if len(text) <= max_len else text[: max_len - 3].rstrip() + "..."


def split_multi(value: str) -> list:
    """Splits a comma-separated preference/activity field into a clean list."""
    if not value:
        return []
    return [v.strip() for v in value.split(",") if v.strip()]


def join_multi(values: list) -> str:
    return ", ".join(sorted(set(v.strip() for v in values if v.strip())))


# ---------------------------------------------------------------------------
# SESSION - simple singleton to hold current logged-in user across frames
# ---------------------------------------------------------------------------
class Session:
    """Holds the currently logged-in user's data in memory for the app's runtime."""

    _current_user = None  # dict: id, full_name, username, email

    @classmethod
    def login(cls, user_row: dict):
        cls._current_user = user_row

    @classmethod
    def logout(cls):
        cls._current_user = None

    @classmethod
    def get_user(cls):
        return cls._current_user

    @classmethod
    def is_authenticated(cls) -> bool:
        return cls._current_user is not None

    @classmethod
    def get_display_name(cls):
        if cls._current_user:
            return cls._current_user.get("full_name") or cls._current_user.get("username")
        return "Guest"
