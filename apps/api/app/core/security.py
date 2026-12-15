"""Authentication, password hashing (Argon2id with scrypt fallback), JWT, and TOTP 2FA."""

import base64
import hashlib
import hmac
import os
import secrets
import struct
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

from app.core.config import get_settings

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerifyMismatchError

    _argon2 = PasswordHasher()
except ImportError:
    _argon2 = None

try:
    import jwt as _pyjwt
except ImportError:
    _pyjwt = None
    from jose import jwt as _jose_jwt

try:
    import pyotp as _pyotp
except ImportError:
    _pyotp = None


def hash_password(plain_password: str) -> str:
    """Hash password with Argon2id (or memory-hard scrypt if argon2-cffi is unavailable)."""
    if _argon2 is not None:
        return _argon2.hash(plain_password)
    salt = os.urandom(16)
    digest = hashlib.scrypt(plain_password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return f"$scrypt${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify plaintext password against Argon2id or scrypt hash."""
    if password_hash.startswith("$scrypt$"):
        try:
            _, salt_b64, digest_b64 = password_hash.split("$")[1:4]
            salt = base64.b64decode(salt_b64)
            expected = base64.b64decode(digest_b64)
            actual = hashlib.scrypt(plain_password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
            return hmac.compare_digest(actual, expected)
        except Exception:
            return False
    if _argon2 is not None:
        try:
            return _argon2.verify(password_hash, plain_password)
        except VerifyMismatchError:
            return False
    return False


def create_token(
    subject: str,
    role: str,
    token_type: str,
    expires_delta: timedelta,
    extra: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT access or refresh token."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    if extra:
        payload.update(extra)
    if _pyjwt is not None:
        return _pyjwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return _jose_jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: str, role: str, session_id: str | None = None) -> str:
    """Issue a short-lived JWT access token bound to optional UserSession ID."""
    settings = get_settings()
    extra = {"sid": session_id} if session_id else None
    return create_token(
        subject=user_id,
        role=role,
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
        extra=extra,
    )


def create_refresh_token(user_id: str, role: str, session_id: str | None = None) -> str:
    """Issue a longer-lived refresh token for HttpOnly cookie rotation."""
    settings = get_settings()
    extra = {"sid": session_id} if session_id else None
    return create_token(
        subject=user_id,
        role=role,
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
        extra=extra,
    )


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT token."""
    settings = get_settings()
    if _pyjwt is not None:
        return _pyjwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    return _jose_jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


def generate_totp_secret() -> str:
    """Generate a base32 TOTP secret for 2FA enrollment."""
    if _pyotp is not None:
        return _pyotp.random_base32()
    return base64.b32encode(os.urandom(20)).decode("ascii")


def build_totp_uri(secret: str, email: str, issuer: str = "PeopleSync") -> str:
    """Build standard otpauth:// provisioning URI for authenticator apps."""
    return f"otpauth://totp/{quote(issuer)}:{quote(email)}?secret={secret}&issuer={quote(issuer)}"


def generate_temporary_password(length: int = 12) -> str:
    """Generate a high-entropy temporary password meeting complexity policy."""
    uppers = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    lowers = "abcdefghijkmnopqrstuvwxyz"
    digits = "23456789"
    specials = "#@!$%"
    pool = uppers + lowers + digits + specials
    chars = [
        secrets.choice(uppers),
        secrets.choice(lowers),
        secrets.choice(digits),
        secrets.choice(specials),
    ] + [secrets.choice(pool) for _ in range(max(4, length - 4))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def verify_totp(secret: str, code: str) -> bool:
    """Validate a 6-digit RFC 6238 TOTP 2FA code."""
    if _pyotp is not None:
        return _pyotp.TOTP(secret).verify(code, valid_window=1)
    key = base64.b32decode(secret.upper() + "=" * ((8 - len(secret) % 8) % 8))
    counter = int(time.time()) // 30
    for offset in (-1, 0, 1):
        msg = struct.pack(">Q", counter + offset)
        digest = hmac.new(key, msg, hashlib.sha1).digest()
        pos = digest[-1] & 0x0F
        truncated = struct.unpack(">I", digest[pos : pos + 4])[0] & 0x7FFFFFFF
        if f"{truncated % 1000000:06d}" == code.strip():
            return True
    return False


def _kyc_key() -> bytes:
    settings = get_settings()
    return hashlib.sha256(f"kyc:{settings.jwt_secret}".encode("utf-8")).digest()


def encrypt_kyc_value(plaintext: str) -> str:
    """Encrypt sensitive KYC fields (PAN/Aadhaar) at rest using HMAC-authenticated stream cipher."""
    cleaned = (plaintext or "").strip()
    if not cleaned:
        return ""
    key = _kyc_key()
    nonce = os.urandom(12)
    raw = cleaned.encode("utf-8")
    pad = hashlib.sha256(key + nonce).digest()
    while len(pad) < len(raw):
        pad += hashlib.sha256(key + nonce + pad).digest()
    ct = bytes(a ^ b for a, b in zip(raw, pad[: len(raw)]))
    tag = hmac.new(key, nonce + ct, hashlib.sha256).digest()[:16]
    return f"enc$v1${base64.b64encode(nonce + tag + ct).decode('ascii')}"


def decrypt_kyc_value(ciphertext: str) -> str:
    """Decrypt and verify integrity tag of an encrypted KYC string."""
    if not ciphertext or not ciphertext.startswith("enc$v1$"):
        return ciphertext or ""
    try:
        blob = base64.b64decode(ciphertext[7:])
        nonce, tag, ct = blob[:12], blob[12:28], blob[28:]
        key = _kyc_key()
        expected = hmac.new(key, nonce + ct, hashlib.sha256).digest()[:16]
        if not hmac.compare_digest(tag, expected):
            return ""
        pad = hashlib.sha256(key + nonce).digest()
        while len(pad) < len(ct):
            pad += hashlib.sha256(key + nonce + pad).digest()
        return bytes(a ^ b for a, b in zip(ct, pad[: len(ct)])).decode("utf-8")
    except Exception:
        return ""


def mask_pan(pan: str) -> str:
    """Mask PAN retaining first 2 and last 2 characters (e.g., AB*****1F)."""
    c = (pan or "").strip().upper()
    if len(c) < 5:
        return "****" if c else ""
    return f"{c[:2]}{'*' * (len(c) - 4)}{c[-2:]}"


def mask_aadhaar(aadhaar: str) -> str:
    """Mask Aadhaar leaving only the trailing 4 digits visible (XXXX-XXXX-1234)."""
    digits = "".join(ch for ch in (aadhaar or "") if ch.isdigit())
    if len(digits) < 4:
        return "XXXX-XXXX-XXXX" if digits else ""
    return f"XXXX-XXXX-{digits[-4:]}"


encrypt_secret = encrypt_kyc_value
decrypt_secret = decrypt_kyc_value
