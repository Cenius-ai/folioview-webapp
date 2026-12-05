"""Password hashing and opaque server-side sessions.

Passwords are salted scrypt hashes (stdlib ``hashlib.scrypt``). Session tokens
are 32 random bytes handed to the browser once; only their SHA-256 digest is
stored server-side, so a leaked database cannot be replayed as a cookie.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import re
import secrets

import aiosqlite

from . import config

_SCRYPT_N = 2 ** 14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s.]+\.[^@\s]+$")


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def utcnow_iso() -> str:
    return utcnow().strftime("%Y-%m-%d %H:%M:%S")


def hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    """Return ``(hash_hex, salt_hex)`` for a password."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return digest.hex(), salt.hex()


def verify_password(password: str, password_hash: str, password_salt: str) -> bool:
    candidate, _ = hash_password(password, password_salt)
    return hmac.compare_digest(candidate, password_hash)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def validate_email(email: str) -> bool:
    return bool(email) and len(email) <= 254 and bool(EMAIL_RE.match(email))


def validate_password(password: str) -> str | None:
    """Return an error message, or None when the password is acceptable."""
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if len(password) > 200:
        return "Password must be 200 characters or fewer."
    return None


async def create_user(
    conn: aiosqlite.Connection,
    *,
    email: str,
    display_name: str,
    password: str,
) -> int:
    password_hash, password_salt = hash_password(password)
    cursor = await conn.execute(
        "INSERT INTO users (email, display_name, password_hash, password_salt, created_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (email.lower(), display_name, password_hash, password_salt, utcnow_iso()),
    )
    return int(cursor.lastrowid)


async def find_user_by_email(conn: aiosqlite.Connection, email: str) -> dict | None:
    cursor = await conn.execute(
        "SELECT * FROM users WHERE email = ?", (email.strip().lower(),)
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def create_default_accounts(conn: aiosqlite.Connection, user_id: int) -> None:
    """Every new account gets two portfolios so the activity form is usable."""
    for name, account_type in config.DEFAULT_ACCOUNTS:
        await conn.execute(
            "INSERT INTO accounts (user_id, name, type, currency, created_at)"
            " VALUES (?, ?, ?, 'USD', ?) ON CONFLICT(user_id, name) DO NOTHING",
            (user_id, name, account_type, utcnow_iso()),
        )


async def start_session(conn: aiosqlite.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = utcnow() + dt.timedelta(days=config.SESSION_TTL_DAYS)
    await conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
        (hash_token(token), user_id, expires.strftime("%Y-%m-%d %H:%M:%S"), utcnow_iso()),
    )
    return token


async def session_user(conn: aiosqlite.Connection, token: str) -> dict | None:
    if not token:
        return None
    cursor = await conn.execute(
        "SELECT u.id, u.email, u.display_name, u.created_at, s.expires_at"
        " FROM sessions s JOIN users u ON u.id = s.user_id"
        " WHERE s.token_hash = ?",
        (hash_token(token),),
    )
    row = await cursor.fetchone()
    if row is None:
        return None
    expires_at = str(row["expires_at"])
    if expires_at <= utcnow_iso():
        await conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))
        await conn.commit()
        return None
    return {
        "id": row["id"],
        "email": row["email"],
        "display_name": row["display_name"],
        "created_at": row["created_at"],
    }


async def revoke_session(conn: aiosqlite.Connection, token: str) -> None:
    if not token:
        return
    await conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))
    await conn.commit()
