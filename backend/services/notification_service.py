"""
MedGuard AI — Notification Service (FCM HTTP v1 / legacy FCM / SSE + RTDB)
=========================================================================
Push delivery is reported honestly:

* With ``FCM_SERVICE_ACCOUNT_JSON`` (inline service-account JSON) or
  ``GOOGLE_APPLICATION_CREDENTIALS`` (path) **and** ``FCM_PROJECT_ID``, an
  OAuth2 access token is obtained with ``google-auth`` and a message is sent
  to the FCM HTTP v1 ``messages:send`` endpoint. The HTTP response decides
  DELIVERED vs FAILED.
* Otherwise, with ``FCM_SERVER_KEY``, the legacy FCM endpoint is used as a
  compatibility fallback (also validated against the HTTP response).
* With neither, status is ``SKIPPED_NO_CREDENTIAL`` — no push is claimed to
  have been sent. The payload is still returned for the SSE caregiver stream
  and Firebase Realtime Database alerts, which are the active escalation
  channels in this build.
"""

import json
import logging
import os
import re
from typing import Dict, Any, List, Optional, Tuple

import requests

logger = logging.getLogger("medguard.notifications")

FCM_ENDPOINT = "https://fcm.googleapis.com/fcm/send"
FCM_V1_ENDPOINT_TEMPLATE = (
    "https://fcm.googleapis.com/v1/projects/{project}/messages:send"
)
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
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
    def _v1_config() -> Optional[Tuple[str, Optional[str], Optional[str]]]:
        """Return ``(project_id, inline_json, credentials_path)`` for FCM v1."""
        project = os.getenv("FCM_PROJECT_ID")
        inline = os.getenv("FCM_SERVICE_ACCOUNT_JSON")
        path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        if not project or not (inline or path):
            return None
        return project, inline or None, path or None

    @staticmethod
    def _v1_access_token(inline: Optional[str], path: Optional[str]) -> str:
        """Exchange a service account for a Firebase Messaging OAuth2 token."""
        from google.auth.transport.requests import Request as GoogleAuthRequest
        from google.oauth2 import service_account

        if inline:
            info = json.loads(inline)
            credentials = service_account.Credentials.from_service_account_info(
                info, scopes=[FCM_SCOPE]
            )
        else:
            credentials = service_account.Credentials.from_service_account_file(
                path, scopes=[FCM_SCOPE]
            )
        credentials.refresh(GoogleAuthRequest())
        if not getattr(credentials, "token", None):
            raise RuntimeError("No OAuth2 access token returned for FCM v1")
        return credentials.token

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
        v1_config = self._v1_config()
        if v1_config:
            return self._dispatch_v1(
                payload, subject_type, subject_id, log_label, *v1_config
            )

        key = self._active_fcm_key()
        if not key:
            # Honest no-op: do not report a delivery that never happened. The
            # caller still receives the payload for SSE / Firebase RTDB use.
            logger.info(
                "[PUSH SKIPPED: NO FCM CREDENTIALS] %s -> %s; "
                "SSE + Firebase RTDB escalation channels remain active",
                log_label, subject_id,
            )
            return {
                "status": SKIPPED_STATUS,
                "payload": payload,
                "http_status": None,
                "tokens_used": 0,
                "mode": "skipped",
                "reason": "FCM v1 service account / FCM_SERVER_KEY not configured; "
                          "SSE + Firebase RTDB are the active escalation channels",
            }

        return self._dispatch_legacy(
            payload, subject_type, subject_id, log_label, key
        )

    def _dispatch_v1(
        self,
        payload: Dict[str, Any],
        subject_type: str,
        subject_id: str,
        log_label: str,
        project_id: str,
        inline: Optional[str],
        path: Optional[str],
    ) -> Dict[str, Any]:
        """Send via FCM HTTP v1 using an OAuth2 service-account token."""
        tokens = self._registered_tokens(subject_type, subject_id)
        topic = re.sub(r"[^A-Za-z0-9_-]", "_",
                       f"medguard_{subject_type}_{subject_id}")
        recipient = tokens[0] if tokens else topic

        message: Dict[str, Any] = {
            "notification": {
                "title": str(payload["notification"].get("title", "")),
                "body": str(payload["notification"].get("body", "")),
            },
            "data": {
                str(k): str(v)
                for k, v in {
                    **payload.get("data", {}),
                    "recipient_type": "device_token" if tokens else "topic",
                }.items()
            },
        }
        if tokens:
            message["token"] = recipient
        else:
            message["topic"] = topic

        endpoint = FCM_V1_ENDPOINT_TEMPLATE.format(project=project_id)
        try:
            oauth_token = self._v1_access_token(inline, path)
            headers = {
                "Authorization": f"Bearer {oauth_token}",
                "Content-Type": "application/json",
            }
            response = requests.post(
                endpoint, json={"message": message},
                headers=headers, timeout=FCM_TIMEOUT_SECONDS,
            )
            http_status = getattr(response, "status_code", None)
            try:
                body = response.json()
            except Exception:
                body = None
            delivered = http_status == 200 and isinstance(body, dict) and bool(body.get("name"))
            status = "DELIVERED" if delivered else "FAILED"
            logger.info("[FCM v1 %s] %s -> %s: HTTP %s", status, log_label,
                        recipient, http_status)
            return {
                "status": status,
                "http_status": http_status,
                "payload": payload,
                "recipient": recipient,
                "tokens_used": len(tokens),
                "mode": "v1",
                "fcm_response": body,
            }
        except Exception as exc:
            logger.warning("[FCM v1 FAILED] %s -> %s: %s", log_label, recipient, exc)
            return {
                "status": "FAILED",
                "http_status": None,
                "payload": payload,
                "recipient": recipient,
                "tokens_used": len(tokens),
                "mode": "v1",
                "error": str(exc),
            }

    def _dispatch_legacy(
        self,
        payload: Dict[str, Any],
        subject_type: str,
        subject_id: str,
        log_label: str,
        key: str,
    ) -> Dict[str, Any]:
        """Compatibility path using the legacy FCM server key endpoint."""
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
                "mode": "legacy",
                "fcm_response": body,
            }
        except Exception as exc:
            logger.warning(f"[FCM FAILED] {log_label} -> {recipient}: {exc}")
            return {
                "status": "FAILED",
                "http_status": None,
                "payload": payload,
                "recipient": recipient,
                "tokens_used": len(tokens),
                "mode": "legacy",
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
