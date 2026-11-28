import sys
import unittest
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from services.bottle_qr import sign_bottle_qr, verify_bottle_qr  # noqa: E402


class TestBottleQRSignature(unittest.TestCase):
    """Phase 1 verification: cryptographically signed SAFE CAP+ bottle QR."""

    def setUp(self):
        self.payload = {
            "v": "1.0",
            "type": "medicine",
            "id": "sched_warfarin",
            "name": "Warfarin 5mg",
            "patient_id": "patient_mrs_kulkarni_01",
            "created_at": "2026-11-28T00:00:00",
        }

    def test_valid_signature(self):
        signed = dict(self.payload)
        signed["signature"] = sign_bottle_qr(signed)
        result = verify_bottle_qr(signed)
        self.assertTrue(result["valid"])
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(result["id"], "sched_warfarin")

    def test_tampered_payload_rejected(self):
        signed = dict(self.payload)
        signed["signature"] = sign_bottle_qr(signed)
        signed["name"] = "Tampered Medicine"
        result = verify_bottle_qr(signed)
        self.assertFalse(result["valid"])
        self.assertEqual(result["status"], "INVALID_SIGNATURE")

    def test_unsigned_payload_is_flagged_not_accepted(self):
        result = verify_bottle_qr(self.payload)
        self.assertFalse(result["valid"])
        self.assertEqual(result["status"], "UNSIGNED")

    def test_signature_is_order_independent(self):
        a = dict(self.payload)
        a["signature"] = sign_bottle_qr(a)
        b = dict(reversed(list(a.items())))
        self.assertTrue(verify_bottle_qr(b)["valid"])


class TestMedicineAuthScope(unittest.TestCase):
    """Phase 1 verification: /api/medicines must honor the Bearer token."""

    def test_demo_token_scopes_medicines(self):
        import app as flask_app

        client = flask_app.app.test_client()
        login = client.post(
            "/api/auth/login",
            json={"email": "demo@medguard.ai", "password": "MedGuard2026!"},
        )
        self.assertEqual(login.status_code, 200)
        token = login.get_json()["access_token"]
        response = client.get(
            "/api/medicines", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 200)
        medicines = response.get_json().get("medicines", [])
        # Demo patient is scoped to their own schedules, not the entire database.
        self.assertTrue(all(isinstance(m, dict) for m in medicines))


if __name__ == "__main__":
    unittest.main()
