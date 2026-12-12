"""Password hashing and session tokens.

Passwords are NEVER stored in plaintext: PBKDF2-HMAC-SHA256 with a random
16-byte salt per user and 200,000 iterations. Sessions are random opaque
tokens stored hashed-side only in the sense that the token itself is the
secret; it is generated with secrets.token_urlsafe and expires.
"""
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from . import config, db

ITERATIONS = 200_000


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    if salt is None:
        salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return digest.hex(), salt.hex()


def verify_password(password: str, password_hash: str, salt_hex: str) -> bool:
    digest, _ = hash_password(password, bytes.fromhex(salt_hex))
    return secrets.compare_digest(digest, password_hash)


def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(days=config.get_session_days())).isoformat()
    conn = db.connect("customers")
    try:
        conn.execute(
            "INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
            (token, user_id, expires),
        )
        conn.commit()
    finally:
        conn.close()
    return token


def get_user_by_token(token: str) -> dict | None:
    conn = db.connect("customers")
    try:
        row = conn.execute(
            """SELECT u.id, u.name, u.email, u.role, u.phone
               FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token = ? AND s.expires_at > ?""",
            (token, datetime.now(timezone.utc).isoformat()),
        ).fetchone()
        return db.row_to_dict(row)
    finally:
        conn.close()


def delete_session(token: str) -> None:
    conn = db.connect("customers")
    try:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()
    finally:
        conn.close()
