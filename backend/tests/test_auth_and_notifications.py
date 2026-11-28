import unittest
import os
import sys
from pathlib import Path
from unittest.mock import patch, Mock

# Add backend directory to path
_BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BACKEND_DIR))

from services.auth_service import (
    hash_password, verify_password, create_access_token, decode_token
)
from services.notification_service import (
    NotificationService, SKIPPED_STATUS, FCM_ENDPOINT,
)
from services.audit_trail import AuditTrailService


class TestAuthAndNotificationIntegration(unittest.TestCase):

    def test_password_hashing_and_verification(self):
        raw_pw = "DoctorSecret123!"
        hashed = hash_password(raw_pw)
        self.assertNotEqual(raw_pw, hashed)
        self.assertTrue(verify_password(hashed, raw_pw))
        self.assertFalse(verify_password(hashed, "WrongPassword"))

    def test_jwt_token_generation_and_decode(self):
        user_id = "usr_test_999"
        email = "physician@hospital.org"
        role = "CLINICIAN"
        token = create_access_token(user_id=user_id, role=role, email=email)
        decoded = decode_token(token)
        self.assertIsNotNone(decoded)
        self.assertEqual(decoded["sub"], user_id)
        self.assertEqual(decoded["role"], role)
        self.assertEqual(decoded["email"], email)

    def test_notification_service_skips_push_without_credentials(self):
        """No FCM key means no fabricated DELIVERED status."""
        notifier = NotificationService()
        with patch.dict(os.environ, {"FCM_SERVER_KEY": ""}):
            result = notifier.send_caregiver_push(
                caregiver_id="caregiver_ramesh_45",
                patient_name="Mrs. Sunita Kulkarni",
                drug_name="Warfarin",
                criticality="HIGH"
            )
        self.assertEqual(result["status"], SKIPPED_STATUS)
        self.assertEqual(result["status"], "SKIPPED_NO_CREDENTIAL")
        self.assertIsNone(result["http_status"])
        self.assertIn("notification", result["payload"])
        self.assertEqual(result["payload"]["data"]["criticality"], "HIGH")

    def test_notification_service_patient_reminder_skips_without_key(self):
        notifier = NotificationService()
        with patch.dict(os.environ, {"FCM_SERVER_KEY": ""}):
            result = notifier.send_patient_reminder(
                patient_id="patient_mrs_kulkarni_01",
                drug_name="Warfarin", dose="5mg", scheduled_time="20:00"
            )
        self.assertEqual(result["status"], SKIPPED_STATUS)
        self.assertIn("to_patient", result["payload"])

    def test_fcm_success_reports_http_status(self):
        notifier = NotificationService()
        response = Mock(status_code=200)
        response.json.return_value = {"message_id": "123", "success": 1}
        with patch.dict(os.environ, {"FCM_SERVER_KEY": "dummy-test-key"}), \
                patch("services.notification_service.requests.post",
                      return_value=response) as post:
            result = notifier.send_caregiver_push(
                caregiver_id="cg_test", patient_name="Test Patient",
                drug_name="Warfarin", criticality="HIGH"
            )
        self.assertEqual(result["status"], "DELIVERED")
        self.assertEqual(result["http_status"], 200)
        post.assert_called_once()
        self.assertEqual(post.call_args.args[0], FCM_ENDPOINT)
        self.assertEqual(post.call_args.kwargs["timeout"], 5)
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"],
                         "key=dummy-test-key")

    def test_fcm_http_failure_reports_failed_status(self):
        notifier = NotificationService()
        response = Mock(status_code=401)
        response.json.return_value = {"error": "Unauthorized"}
        with patch.dict(os.environ, {"FCM_SERVER_KEY": "dummy-test-key"}), \
                patch("services.notification_service.requests.post",
                      return_value=response):
            result = notifier.send_patient_reminder(
                patient_id="patient_test", drug_name="Warfarin",
                dose="5mg", scheduled_time="20:00"
            )
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["http_status"], 401)


if __name__ == "__main__":
    unittest.main()
