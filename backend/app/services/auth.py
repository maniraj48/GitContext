"""Accounts, sessions, and per-user LLM API keys.

Passwords are hashed with PBKDF2-HMAC-SHA256 and a random salt.
Session tokens are random; only their SHA-256 hash is stored.
User API keys are encrypted at rest with Fernet, using a key derived
from APP_SECRET (or a generated secret file in the data directory).
Keys are never returned to the client after saving.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet, InvalidToken

from ..config import settings

PBKDF2_ITERATIONS = 240_000
SESSION_DAYS = 30


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt, PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt_hex, digest_hex = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def session_expiry() -> str:
    return (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()


def _app_secret() -> bytes:
    if settings.app_secret:
        return settings.app_secret.encode()
    secret_file = settings.data_dir / ".app_secret"
    if secret_file.exists():
        return secret_file.read_bytes().strip()
    secret = secrets.token_bytes(32)
    secret_file.write_bytes(secret)
    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return secret


def _fernet() -> Fernet:
    key = base64.urlsafe_b64encode(hashlib.sha256(_app_secret()).digest())
    return Fernet(key)


def encrypt_api_key(api_key: str) -> str:
    return _fernet().encrypt(api_key.encode()).decode()


def decrypt_api_key(encrypted: str) -> str | None:
    try:
        return _fernet().decrypt(encrypted.encode()).decode()
    except (InvalidToken, ValueError):
        return None
