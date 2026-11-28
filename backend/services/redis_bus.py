"""
MedGuard AI — Redis cross-process fan-out for caregiver SSE alerts
=================================================================

The local in-process queue used by ``/api/caregiver/stream`` only reaches
clients attached to one worker. This module adds an optional Redis pub/sub
channel (``caregiver:alerts``) so alerts can cross worker/process boundaries.

Degradation is deliberate and silent-safe: when ``REDIS_URL`` is unset or
Redis cannot be reached, ``publish_alert()`` returns ``False`` and
``alert_listener()`` yields nothing. Callers continue to use their local
queues, so the SSE stream never depends on Redis being healthy.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any, Dict, Iterator, Optional

logger = logging.getLogger("medguard.redis_bus")

ALERT_CHANNEL = "caregiver:alerts"
CONNECT_TIMEOUT_SECONDS = 0.25
SOCKET_TIMEOUT_SECONDS = 0.25

_client: Optional[Any] = None
_client_url: Optional[str] = None
_lock = threading.RLock()


def reset_client() -> None:
    """Forget the cached connection (used after errors and in tests)."""
    global _client, _client_url
    with _lock:
        _client = None
        _client_url = None


def get_redis_client():
    """Return a healthy Redis client, or ``None`` when Redis is unavailable.

    ``REDIS_URL`` is read on every call so runtime configuration changes and
    test patches are honoured without re-importing the module.
    """
    global _client, _client_url
    url = os.getenv("REDIS_URL") or None
    if not url:
        return None

    with _lock:
        if _client is None or _client_url != url:
            try:
                import redis  # imported lazily: Redis is an optional dependency
                candidate = redis.Redis.from_url(
                    url,
                    socket_connect_timeout=CONNECT_TIMEOUT_SECONDS,
                    socket_timeout=SOCKET_TIMEOUT_SECONDS,
                    decode_responses=True,
                )
                candidate.ping()  # short timeout: never block request handling
                _client, _client_url = candidate, url
            except Exception as exc:
                logger.warning(f"Redis unavailable; using local SSE queues only: {exc}")
                _client, _client_url = None, None
        return _client


def is_available() -> bool:
    """True when a Redis connection could be established."""
    return get_redis_client() is not None


def publish_alert(payload: Dict[str, Any]) -> bool:
    """Publish an alert payload to ``caregiver:alerts``.

    Returns ``True`` when published, ``False`` when Redis is unavailable or the
    publish fails. The caller must still fan out to its local queues.
    """
    client = get_redis_client()
    if client is None:
        return False
    try:
        client.publish(ALERT_CHANNEL, json.dumps(payload, default=str))
        return True
    except Exception as exc:
        logger.warning(f"Redis alert publish failed: {exc}")
        reset_client()
        return False


def alert_listener(
    timeout: float = 1.0, stop_event: Optional[threading.Event] = None
) -> Iterator[Dict[str, Any]]:
    """Yield decoded alert payloads from ``caregiver:alerts``.

    With no Redis configured (or a connection failure) the generator simply
    yields nothing. ``stop_event`` lets a consumer shut the listener down
    promptly instead of waiting for the next poll timeout.
    """
    client = get_redis_client()
    if client is None:
        return

    pubsub = None
    try:
        pubsub = client.pubsub()
        pubsub.subscribe(ALERT_CHANNEL)
        while stop_event is None or not stop_event.is_set():
            message = pubsub.get_message(
                timeout=max(0.05, min(float(timeout), 1.0)),
                ignore_subscribe_messages=True,
            )
            if not message or message.get("type") != "message":
                continue
            data = message.get("data")
            if isinstance(data, bytes):
                try:
                    data = data.decode("utf-8")
                except Exception:
                    continue
            if not isinstance(data, str):
                continue
            try:
                decoded = json.loads(data)
            except (ValueError, TypeError):
                continue
            if isinstance(decoded, dict):
                yield decoded
    except Exception as exc:
        logger.warning(f"Redis alert listener stopped: {exc}")
        reset_client()
    finally:
        if pubsub is not None:
            try:
                pubsub.close()
            except Exception:
                pass
