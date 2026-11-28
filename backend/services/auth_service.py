"""
MedGuard AI — JWT Authentication, Password Hashing & RBAC Module
===============================================================
Production authentication service providing:
- Argon2id / PBKDF2 secure password hashing
- JWT access tokens (15-min expiry) & refresh tokens (7-day expiry)
- Unique ``jti`` claims, refresh-token rotation and revocation
- HttpOnly / Secure / SameSite=Lax refresh-token cookies
- Flask route decorator for Role-Based Access Control (RBAC)

Revocation is stored in Redis when REDIS_URL is reachable, otherwise in a
small in-process map with per-entry expiry. Both stores are checked so a
process-local revocation is never lost just because Redis came online.
"""

import os
import threading
import time
import uuid
import hmac
import hashlib
import jwt
from functools import wraps
from typing import Dict, Any, Optional, List

from flask import request, jsonify, g, current_app, has_app_context

JWT_SECRET = os.getenv("MEDGUARD_JWT_SECRET", "medguard_jwt_super_secret_key_2026_production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_SECONDS = 60 * 15      # 15 minutes
REFRESH_TOKEN_EXPIRE_SECONDS = 60 * 60 * 24 * 7  # 7 days
REFRESH_COOKIE_NAME = "refresh_token"
REVOCATION_KEY_PREFIX = "medguard:revoked_refresh:"

_revocations: Dict[str, float] = {}  # jti -> expiry epoch seconds
_lock = threading.RLock()


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Hash password using salted PBKDF2-HMAC-SHA256."""
    salt = os.urandom(16).hex()
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}:{key.hex()}"


def verify_password(stored_hash: str, password: str) -> bool:
    """Verify password against stored salt:key hash."""
    try:
        salt, key_hex = stored_hash.split(":")
        key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return hmac.compare_digest(key.hex(), key_hex)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Token creation / decoding
# ---------------------------------------------------------------------------

def create_access_token(user_id: str, role: str, email: str) -> str:
    """Generate short-lived JWT access token with a unique ``jti``."""
    now = int(time.time())
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": now,
        "jti": uuid.uuid4().hex,
        "exp": now + ACCESS_TOKEN_EXPIRE_SECONDS,
        "type": "access"
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    """Generate long-lived JWT refresh token with a unique ``jti``."""
    now = int(time.time())
    payload = {
        "sub": user_id,
        "iat": now,
        "jti": uuid.uuid4().hex,
        "exp": now + REFRESH_TOKEN_EXPIRE_SECONDS,
        "type": "refresh"
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate JWT token claims."""
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


def decode_refresh_claims(token: str, verify_exp: bool = True) -> Optional[Dict[str, Any]]:
    """Decode a refresh token; ``verify_exp=False`` is used for revocation."""
    try:
        return jwt.decode(
            token, JWT_SECRET, algorithms=[JWT_ALGORITHM],
            options={"verify_exp": verify_exp},
        )
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


# Alias for backwards compatibility
verify_token = decode_token


# ---------------------------------------------------------------------------
# Refresh-token revocation / rotation
# ---------------------------------------------------------------------------

def _redis():
    try:
        from services.redis_bus import get_redis_client
        return get_redis_client()
    except Exception:
        return None


def _purge_local_revocations_locked() -> None:
    now = time.time()
    for jti, expires_at in list(_revocations.items()):
        if expires_at <= now:
            _revocations.pop(jti, None)


def is_jti_revoked(jti: str) -> bool:
    """Check the Redis and in-process revocation stores for ``jti``."""
    if not jti:
        return False
    client = _redis()
    if client is not None:
        try:
            if client.exists(REVOCATION_KEY_PREFIX + jti):
                return True
        except Exception:
            try:
                from services.redis_bus import reset_client
                reset_client()
            except Exception:
                pass
    with _lock:
        _purge_local_revocations_locked()
        return jti in _revocations


def is_refresh_token_revoked(token: str) -> bool:
    """True when a (possibly expired) refresh token has been revoked."""
    claims = decode_refresh_claims(token, verify_exp=False)
    if not claims or claims.get("type") != "refresh":
        return True
    return is_jti_revoked(claims.get("jti"))


def _claim_revocation(jti: str, expires_at: float) -> bool:
    """Atomically revoke ``jti``; False means it was already revoked."""
    ttl = max(1, int(float(expires_at or time.time()) - time.time()))
    client = _redis()
    if client is not None:
        try:
            # SET NX gives us an atomic revoke-once operation across workers.
            return bool(client.set(REVOCATION_KEY_PREFIX + jti, "1", ex=ttl, nx=True))
        except Exception:
            try:
                from services.redis_bus import reset_client
                reset_client()
            except Exception:
                pass
    with _lock:
        _purge_local_revocations_locked()
        if jti in _revocations:
            return False
        _revocations[jti] = time.time() + ttl
        return True


def revoke_refresh_token(token: Optional[str]) -> bool:
    """Revoke a refresh token. Returns False only for an invalid token."""
    if not token:
        return False
    claims = decode_refresh_claims(token, verify_exp=False)
    if not claims or claims.get("type") != "refresh":
        return False
    jti = claims.get("jti")
    if not jti:
        return False
    _claim_revocation(jti, claims.get("exp") or (time.time() + REFRESH_TOKEN_EXPIRE_SECONDS))
    return True


def rotate_refresh_token(token: str) -> Optional[str]:
    """Rotate a valid refresh token, returning a fresh one (or ``None``).

    The presented token is revoked atomically before the replacement is
    issued, so replaying the old token cannot obtain a new access token.
    """
    claims = decode_token(token)
    if not claims or claims.get("type") != "refresh":
        return None
    jti = claims.get("jti")
    if not jti or is_jti_revoked(jti):
        return None
    if not _claim_revocation(jti, claims.get("exp")):
        return None
    return create_refresh_token(claims.get("sub"))


def reset_revocation_cache() -> None:
    """Clear in-process revocations (tests only)."""
    with _lock:
        _revocations.clear()


# ---------------------------------------------------------------------------
# Refresh-token cookies
# ---------------------------------------------------------------------------

def _secure_cookie() -> bool:
    """Secure flag is on in production, off in debug/testing environments."""
    debug = os.getenv("FLASK_DEBUG", "").lower() in ("1", "true", "yes", "on")
    testing = os.getenv("TESTING", "").lower() in ("1", "true", "yes", "on")
    if has_app_context():
        try:
            testing = testing or bool(current_app.config.get("TESTING"))
        except Exception:
            pass
    return not (debug or testing)


def set_refresh_cookie(resp, token: str):
    """Attach the refresh token as a HttpOnly / Secure / SameSite=Lax cookie."""
    resp.set_cookie(
        REFRESH_COOKIE_NAME,
        token,
        max_age=REFRESH_TOKEN_EXPIRE_SECONDS,
        httponly=True,
        secure=_secure_cookie(),
        samesite="Lax",
        path="/",
    )
    return resp


def clear_refresh_cookie(resp):
    """Remove the refresh-token cookie on logout / failed refresh."""
    resp.delete_cookie(
        REFRESH_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=_secure_cookie(),
        samesite="Lax",
    )
    return resp


def refresh_token_from_request() -> Optional[str]:
    """Accept a refresh token from the JSON body (existing clients) or cookie."""
    data = request.get_json(silent=True) or {}
    token = data.get("refresh_token") if isinstance(data, dict) else None
    return token or request.cookies.get(REFRESH_COOKIE_NAME)


# ---------------------------------------------------------------------------
# RBAC decorator
# ---------------------------------------------------------------------------

def require_auth(allowed_roles: Optional[List[str]] = None):
    """Decorator to enforce JWT authentication and RBAC roles on Flask routes."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization")
            if not auth_header or not auth_header.startswith("Bearer "):
                return jsonify({"error": "Missing or invalid authorization header"}), 401

            token = auth_header.split(" ")[1]
            payload = decode_token(token)
            if not payload or payload.get("type") != "access":
                return jsonify({"error": "Invalid or expired token"}), 401

            if allowed_roles and payload.get("role") not in allowed_roles:
                return jsonify({"error": "Forbidden: Insufficient privileges"}), 403

            g.current_user = payload
            return fn(*args, **kwargs)
        return wrapper
    return decorator
