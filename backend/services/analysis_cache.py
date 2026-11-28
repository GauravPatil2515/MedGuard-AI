"""
MedGuard AI — short-lived, in-process safety analysis cache
===========================================================

Caches ``analyze_regimen`` reports for one hour, keyed by a SHA-256 digest of
the sorted, normalized drug set plus the (non-identified) clinical context.

Privacy rules
-------------
* Only digests are used as keys — no raw drug names, patient ids, or context
  values are retained in the key.
* Reports are sanitized before storage: PHI-style identifying fields are
  removed recursively, so a cached entry can never echo a patient identifier
  back to a different request.
* Values are deep-copied on write and on read, so callers cannot mutate the
  cached entry (or another caller's response).
"""

from __future__ import annotations

import copy
import hashlib
import json
import threading
import time
from typing import Any, Callable, Dict, Iterable, Optional

CACHE_TTL_SECONDS = 60 * 60  # 1 hour
MAX_ENTRIES = 512

# Fields stripped recursively from cached reports. Clinical context keys such
# as age/condition remain for risk scoring; identity fields never do.
PHI_FIELDS = frozenset({
    "patient_id", "patient_name", "user_id", "caregiver_id", "name",
    "full_name", "first_name", "last_name", "email", "phone", "mobile",
    "address", "dob", "date_of_birth", "birth_date", "aadhaar", "ssn",
    "device_token", "token", "id", "prescription_id", "qr_data",
})

_lock = threading.RLock()
_entries: Dict[str, tuple] = {}  # key -> (expires_at, report)


def _normalize_drug(name: Any) -> str:
    text = str(name).strip().lower()
    if not text:
        return ""
    try:
        from services.drug_dictionary import normalize_drug_name
        record = normalize_drug_name(str(name))
        if record:
            generic = record.get("generic") or record.get("brand")
            if generic:
                return str(generic).strip().lower()
    except Exception:
        pass
    return text


def make_cache_key(
    drugs: Optional[Iterable[Any]], context: Optional[Dict[str, Any]] = None
) -> str:
    """SHA-256 over the sorted normalized drug set plus context JSON."""
    normalized = sorted({n for n in (_normalize_drug(d) for d in (drugs or [])) if n})
    try:
        context_json = json.dumps(
            context or {}, sort_keys=True, separators=(",", ":"), default=str
        )
    except (TypeError, ValueError):
        context_json = str(context)
    material = json.dumps(
        {"drugs": normalized, "context": context_json},
        sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def sanitize_for_cache(report: Any) -> Any:
    """Recursively drop PHI-identifying fields from a report before storage."""
    if isinstance(report, dict):
        return {
            str(k): sanitize_for_cache(v)
            for k, v in report.items()
            if str(k).lower() not in PHI_FIELDS
        }
    if isinstance(report, list):
        return [sanitize_for_cache(v) for v in report]
    if isinstance(report, tuple):
        return tuple(sanitize_for_cache(v) for v in report)
    return report


def get_cached(key: str) -> Optional[Dict[str, Any]]:
    """Return a copy of a live cached report, or ``None`` on miss/expiry."""
    with _lock:
        entry = _entries.get(key)
        if not entry:
            return None
        expires_at, report = entry
        if expires_at <= time.time():
            del _entries[key]
            return None
        return copy.deepcopy(report)


def cache_report(key: str, report: Dict[str, Any]) -> None:
    """Store a sanitized deep copy with the standard TTL."""
    if not isinstance(report, dict):
        return
    with _lock:
        if len(_entries) >= MAX_ENTRIES:
            # Simple FIFO eviction keeps the cache bounded.
            oldest = min(_entries, key=lambda k: _entries[k][0])
            _entries.pop(oldest, None)
        _entries[key] = (
            time.time() + CACHE_TTL_SECONDS,
            copy.deepcopy(sanitize_for_cache(report)),
        )


def get_or_compute(
    drugs: Optional[Iterable[Any]],
    context: Optional[Dict[str, Any]],
    compute: Callable[[], Dict[str, Any]],
) -> tuple:
    """Convenience wrapper: ``(report, cache_hit)`` from cache or compute."""
    key = make_cache_key(drugs, context)
    cached = get_cached(key)
    if cached is not None:
        return cached, True
    report = compute() or {}
    cache_report(key, report)
    return report, False


def clear_cache() -> None:
    """Drop all cached entries (used by tests and deployments)."""
    with _lock:
        _entries.clear()
