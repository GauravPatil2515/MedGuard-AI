"""
SAFE CAP+ cryptographically signed bottle QR payloads
=====================================================

A bottle QR is only trusted when it carries an HMAC-SHA256 signature produced
with the deployment's MEDGUARD_JWT_SECRET.  This module is the single source
of truth for both signing (``/api/medicines/generate-qr``) and verification
(``/api/rx/scan``).

The signature covers every payload field except ``signature`` itself, using a
canonical JSON serialization so that key ordering cannot change the digest.
"""

import os
import json
import hmac
import hashlib
from typing import Any, Dict

SIGNING_SECRET = os.getenv(
    "MEDGUARD_JWT_SECRET", "medguard_jwt_super_secret_key_2026_production"
).encode("utf-8")


def canonical_payload(payload: Dict[str, Any]) -> str:
    """Deterministic serialization of a QR payload (signature excluded)."""
    clean = {k: v for k, v in payload.items() if k != "signature"}
    return json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sign_bottle_qr(payload: Dict[str, Any]) -> str:
    """Return the hex HMAC-SHA256 signature for a bottle QR payload."""
    return hmac.new(
        SIGNING_SECRET, canonical_payload(payload).encode("utf-8"), hashlib.sha256
    ).hexdigest()


def verify_bottle_qr(payload: Any) -> Dict[str, Any]:
    """Validate a bottle QR payload.

    Returns:
        dict with ``valid`` (bool), ``status`` (one of VALID / UNSIGNED /
        INVALID_SIGNATURE / INVALID_PAYLOAD) and the verified medicine ``id``.

    Unsigned payloads are reported as invalid but do NOT raise a 403 in the
    scan route; they are treated as legacy/untrusted input. A payload that
    carries a *bad* signature is rejected outright.
    """
    if not isinstance(payload, dict):
        return {"valid": False, "status": "INVALID_PAYLOAD"}

    signature = payload.get("signature")
    if not signature:
        return {"valid": False, "status": "UNSIGNED", "id": payload.get("id")}

    expected = sign_bottle_qr(payload)
    if not hmac.compare_digest(str(signature), expected):
        return {"valid": False, "status": "INVALID_SIGNATURE", "id": payload.get("id")}

    return {"valid": True, "status": "VALID", "id": payload.get("id")}
