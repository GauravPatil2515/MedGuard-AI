"""
MedGuard AI — Notification Service (FCM push / SSE + Firebase RTDB fallback)
==========================================================================
Push delivery is reported honestly:

* With ``FCM_SERVER_KEY`` configured, a request is made to the legacy FCM
  endpoint and the HTTP result determines DELIVERED vs FAILED.
* Without a key, no push is claimed to have been sent: status is
  ``SKIPPED_NO_CREDENTIAL``. The payload is still built and logged so the
  SSE caregiver stream and Firebase Realtime Database alerts (the real
  escalation channels in this build) can consume it.
"""

import logging
import os
import re
from typing import Dict, Any, List, Optional

import requests

logger = logging.getLogger("medguard.notifications")

FCM_ENDPOINT = "https://fcm.googleapis.com/fcm/send"
FCM_TIMEOUT_SECONDS = 5
SKIPPED_STATUS = "SKIPPED_NO_CREDENTIAL"


class NotificationService:
    def __init__(self):
        self.fcm_server_key = os.getenv("FCM_SERVER_KEY", None)
        self.apns_cert_path = os.getenv("APNS_CERT_PATH", None)

    def _active_fcm_key(self) -> Optional[str]:
        # Read at call time as well as construction time so a key configured
        # after startup (or in a test) is honored.
        return os.getenv("FCM_SERVER_KEY") or self.fcm_server_key

    @staticmethod
    def _registered_tokens(subject_type: str, subject_id: str) -> List[str]:
        """Look up persisted device tokens for the alert recipient."""
        try:
            from services.sqlalchemy_service import get_device_tokens
            return [d["token"] for d in get_device_tokens(subject_type, subject_id)]
        except Exception as exc:
            logger.warning(f"Device token lookup failed: {exc}")
            return []

    def _dispatch(
        self,
        payload: Dict[str, Any],
        subject_type: str,
        subject_id: str,
        log_label: str,
    ) -> Dict[str, Any]:
        key = self._active_fcm_key()
        if not key:
            # Honest no-op: do not report a delivery that never happened. The
            # caller still receives the payload for SSE / Firebase RTDB use.
            logger.info(
                f"[PUSH SKIPPED: NO FCM_SERVER_KEY] {log_label} -> {subject_id}; "
                "SSE + Firebase RTDB escalation channels remain active"
            )
            return {
                "status": SKIPPED_STATUS,
                "payload": payload,
                "http_status": None,
                "reason": "FCM_SERVER_KEY not configured; "
                          "SSE + Firebase RTDB are the active escalation channels",
            }

        tokens = self._registered_tokens(subject_type, subject_id)
        # A topic recipient is only a best-effort fallback when no device has
        # registered; delivery still depends on the HTTP response from FCM.
        topic = "/topics/" + re.sub(r"[^A-Za-z0-9_-]", "_",
                                    f"medguard_{subject_type}_{subject_id}")
        recipient = tokens[0] if tokens else topic
        fcm_payload = {
            "to": recipient,
            "notification": payload["notification"],
            "data": {
                **payload.get("data", {}),
                "recipient_type": "device_token" if tokens else "topic",
            },
        }
        headers = {
            "Authorization": f"key={key}",
            "Content-Type": "application/json",
        }

        try:
            response = requests.post(
                FCM_ENDPOINT, json=fcm_payload, headers=headers,
                timeout=FCM_TIMEOUT_SECONDS,
            )
            http_status = getattr(response, "status_code", None)
            body = None
            try:
                body = response.json()
            except Exception:
                body = None

            delivered = http_status == 200
            if isinstance(body, dict):
                # Legacy FCM returns 200 even for some failures; success must
                # be present in the response body as well.
                delivered = delivered and (
                    bool(body.get("message_id"))
                    or (body.get("success") or 0) >= 1
                )
            status = "DELIVERED" if delivered else "FAILED"
            logger.info(
                f"[FCM {status}] {log_label} -> {recipient}: HTTP {http_status}"
            )
            return {
                "status": status,
                "http_status": http_status,
                "payload": payload,
                "recipient": recipient,
                "tokens_used": len(tokens),
                "fcm_response": body,
            }
        except Exception as exc:
            logger.warning(f"[FCM FAILED] {log_label} -> {recipient}: {exc}")
            return {
                "status": "FAILED",
                "http_status": None,
                "payload": payload,
                "recipient": recipient,
                "error": str(exc),
            }

    def send_caregiver_push(
        self,
        caregiver_id: str,
        patient_name: str,
        drug_name: str,
        criticality: str,
        title: str = "⚠️ Critical Dose Alert",
        body: Optional[str] = None
    ) -> Dict[str, Any]:
        """Dispatch an urgent push alert to a caregiver's registered device."""
        if not body:
            body = f"{patient_name} missed high-criticality medication: {drug_name}. Immediate action required."

        payload = {
            "to_caregiver": caregiver_id,
            "notification": {
                "title": title,
                "body": body,
                "priority": "high",
                "sound": "critical_alarm.wav"
            },
            "data": {
                "patient_name": patient_name,
                "drug_name": drug_name,
                "criticality": criticality,
                "type": "MISSED_DOSE_ESCALATION"
            }
        }
        return self._dispatch(payload, "caregiver", caregiver_id,
                              "caregiver push")

    def send_patient_reminder(
        self,
        patient_id: str,
        drug_name: str,
        dose: str,
        scheduled_time: str
    ) -> Dict[str, Any]:
        """Dispatch a scheduled reminder to a patient's registered device."""
        body = f"Time to take your {drug_name} ({dose})."
        payload = {
            "to_patient": patient_id,
            "notification": {
                "title": "💊 Medication Reminder",
                "body": body
            },
            "data": {
                "drug_name": drug_name,
                "dose": dose,
                "scheduled_time": scheduled_time
            }
        }
        return self._dispatch(payload, "patient", patient_id,
                              "patient reminder")
