"""Patient-scoped authorization (IDOR) and supporting persistence tests."""

import sys
import tempfile
import unittest
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models.db_models import (
    Base, Patient, Caregiver, PatientCaregiverLink, MedicationSchedule,
    DoseEvent, SafetyAssessment, CriticalityLevel, DoseStatus,
)
from services import sqlalchemy_service as db
from services.auth_service import create_access_token
from services.access_control import can_access_patient, allowed_patient_ids

import app as flask_app  # noqa: E402 — imports the Flask application under test


AUTH_HEADER = "Authorization"


class AccessControlTestCase(unittest.TestCase):
    """Run every test against an isolated in-memory-style SQLite file."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        db_path = Path(self._tmp.name) / "access_control.db"
        self.engine = create_engine(f"sqlite:///{db_path}")
        Base.metadata.create_all(self.engine)

        self._old_engine = db._engine
        self._old_factory = db._session_factory
        db._engine = self.engine
        db._session_factory = sessionmaker(
            bind=self.engine, expire_on_commit=False
        )

        session = db.get_session()
        try:
            session.add_all([
                Patient(id="patient_A", user_id="user_a", name="Patient A", age=70),
                Patient(id="patient_B", user_id="user_b", name="Patient B", age=71),
                Patient(id="patient_mrs_kulkarni_01",
                        name="Mrs. Sumitra Kulkarni", age=68),
                Caregiver(id="cg_A", user_id="user_cg_a", name="Caregiver A"),
                Caregiver(id="cg_B", user_id="user_cg_b", name="Caregiver B"),
                PatientCaregiverLink(id="link_A", patient_id="patient_A",
                                     caregiver_id="cg_A"),
                PatientCaregiverLink(id="link_B", patient_id="patient_B",
                                     caregiver_id="cg_B"),
                MedicationSchedule(
                    id="sched_A", patient_id="patient_A", brand_name="Aspirin 75mg",
                    generic_name="Aspirin", dose="75mg", frequency="OD",
                    scheduled_times=["08:00"], criticality=CriticalityLevel.MEDIUM,
                    is_active=True,
                ),
                MedicationSchedule(
                    id="sched_B", patient_id="patient_B", brand_name="Warfarin 5mg",
                    generic_name="Warfarin", dose="5mg", frequency="OD",
                    scheduled_times=["20:00"], criticality=CriticalityLevel.HIGH,
                    is_active=True,
                ),
                DoseEvent(id="event_A", schedule_id="sched_A",
                          patient_id="patient_A", scheduled_time="2026-11-28T08:00:00",
                          status=DoseStatus.TAKEN),
                SafetyAssessment(id="assessment_A", patient_id="patient_A",
                                 drugs_analyzed="[]", overall_status="SAFE",
                                 details="{}"),
                SafetyAssessment(id="assessment_B", patient_id="patient_B",
                                 drugs_analyzed="[]", overall_status="CRITICAL",
                                 details="{}"),
            ])
            session.commit()
        finally:
            session.close()

        self.client = flask_app.app.test_client()
        self.tokens = {
            "patient_a": create_access_token("user_a", "PATIENT", "a@example.com"),
            "patient_b": create_access_token("user_b", "PATIENT", "b@example.com"),
            "caregiver_a": create_access_token("user_cg_a", "CAREGIVER", "cga@example.com"),
            "admin": create_access_token("usr_demo_admin", "ADMIN", "admin@medguard.ai"),
            "demo": create_access_token("patient_mrs_kulkarni_01", "PATIENT",
                                        "demo@medguard.ai"),
        }

    def tearDown(self):
        db._engine = self._old_engine
        db._session_factory = self._old_factory
        self.engine.dispose()
        self._tmp.cleanup()

    def headers(self, token_name):
        return {AUTH_HEADER: f"Bearer {self.tokens[token_name]}"}

    def test_patient_can_read_only_own_patient(self):
        response = self.client.get("/api/patients/patient_A",
                                   headers=self.headers("patient_a"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["name"], "Patient A")

        response = self.client.get("/api/patients/patient_B",
                                   headers=self.headers("patient_a"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["code"], "PATIENT_ACCESS_DENIED")

        response = self.client.get("/api/patients/patient_A")
        self.assertEqual(response.status_code, 401)

    def test_admin_can_read_both_patients(self):
        for patient_id in ("patient_A", "patient_B"):
            response = self.client.get(f"/api/patients/{patient_id}",
                                       headers=self.headers("admin"))
            self.assertEqual(response.status_code, 200, patient_id)
            self.assertEqual(response.get_json()["id"], patient_id)

    def test_demo_patient_token_reads_own_patient_but_not_another(self):
        """Explicit Flask test-client check for the shipped demo account."""
        own = self.client.get("/api/patients/patient_mrs_kulkarni_01",
                              headers=self.headers("demo"))
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.get_json()["name"], "Mrs. Sumitra Kulkarni")

        other = self.client.get("/api/patients/patient_B",
                                headers=self.headers("demo"))
        self.assertEqual(other.status_code, 403)

        for patient_id in ("patient_mrs_kulkarni_01", "patient_B"):
            admin_read = self.client.get(f"/api/patients/{patient_id}",
                                         headers=self.headers("admin"))
            self.assertEqual(admin_read.status_code, 200, patient_id)

    def test_caregiver_a_cannot_read_patient_b(self):
        endpoints = [
            "/api/patients/patient_A",
            "/api/patients/patient_A/caregivers",
            "/api/patients/patient_A/schedules",
            "/api/patients/patient_A/schedule/today",
            "/api/patients/patient_A/adherence",
        ]
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint):
                self.assertEqual(
                    self.client.get(endpoint, headers=self.headers("caregiver_a")).status_code,
                    200,
                )

        denied = [path.replace("patient_A", "patient_B") for path in endpoints]
        for endpoint in denied:
            with self.subTest(endpoint=endpoint):
                self.assertEqual(
                    self.client.get(endpoint, headers=self.headers("caregiver_a")).status_code,
                    403,
                )

        self.assertEqual(
            self.client.get("/api/caregivers/cg_A/patients",
                            headers=self.headers("caregiver_a")).status_code, 200)
        self.assertEqual(
            self.client.get("/api/caregivers/cg_B/patients",
                            headers=self.headers("caregiver_a")).status_code, 403)
        self.assertEqual(
            self.client.get("/api/caregivers/cg_B/patients",
                            headers=self.headers("admin")).status_code, 200)

    def test_medicines_are_scoped_to_accessible_patients(self):
        own = self.client.get("/api/medicines", headers=self.headers("patient_a"))
        self.assertEqual(own.status_code, 200)
        names = [m["name"] for m in own.get_json()["medicines"]]
        self.assertEqual(names, ["Aspirin 75mg"])

        # An explicit other-patient id is refused rather than silently scoped.
        other = self.client.get("/api/medicines?patient_id=patient_B",
                                headers=self.headers("patient_a"))
        self.assertEqual(other.status_code, 403)

        admin = self.client.get("/api/medicines", headers=self.headers("admin"))
        self.assertEqual(admin.status_code, 200)
        self.assertEqual(len(admin.get_json()["medicines"]), 2)

    def test_qr_generation_and_schedule_creation_are_scoped(self):
        denied_qr = self.client.post(
            "/api/medicines/generate-qr",
            json={"medicine_id": "sched_B"},
            headers=self.headers("patient_a"),
        )
        self.assertEqual(denied_qr.status_code, 403)

        allowed_qr = self.client.post(
            "/api/medicines/generate-qr",
            json={"medicine_id": "sched_A"},
            headers=self.headers("patient_a"),
        )
        self.assertEqual(allowed_qr.status_code, 200)
        self.assertEqual(allowed_qr.get_json()["qr_data"]["patient_id"], "patient_A")

        denied_schedule = self.client.post(
            "/api/schedules",
            json={"patient_id": "patient_B", "drug_name": "Warfarin"},
            headers=self.headers("patient_a"),
        )
        self.assertEqual(denied_schedule.status_code, 403)

        allowed_schedule = self.client.post(
            "/api/schedules",
            json={"patient_id": "patient_A", "drug_name": "Vitamin D"},
            headers=self.headers("patient_a"),
        )
        self.assertEqual(allowed_schedule.status_code, 201)

    def test_risk_flags_are_scoped(self):
        own = self.client.get("/api/prescriptions/risk-flags",
                              headers=self.headers("patient_a"))
        self.assertEqual(own.status_code, 200)
        self.assertEqual([f["id"] for f in own.get_json()["flags"]], ["assessment_A"])

        other = self.client.get("/api/prescriptions/risk-flags?patient_id=patient_B",
                                headers=self.headers("patient_a"))
        self.assertEqual(other.status_code, 403)

        admin = self.client.get("/api/prescriptions/risk-flags",
                                headers=self.headers("admin"))
        self.assertEqual(admin.status_code, 200)
        self.assertEqual(admin.get_json()["count"], 2)

    def test_device_token_registration_is_persisted_and_deduped(self):
        payload = {"token": "device-token-abc", "platform": "android"}
        first = self.client.post("/api/notifications/register-device",
                                 json=payload, headers=self.headers("patient_a"))
        self.assertEqual(first.status_code, 201)
        self.assertTrue(first.get_json()["created"])

        second = self.client.post("/api/notifications/register-device",
                                  json=payload, headers=self.headers("patient_a"))
        self.assertEqual(second.status_code, 201)
        self.assertFalse(second.get_json()["created"])

        session = db.get_session()
        try:
            tokens = session.query(db.DeviceToken).filter(
                db.DeviceToken.token == "device-token-abc"
            ).all()
            self.assertEqual(len(tokens), 1)
            self.assertEqual(tokens[0].subject_type, "patient")
            self.assertEqual(tokens[0].subject_id, "patient_A")
        finally:
            session.close()

        # Caregiver recipients are looked up by their mapped caregiver id.
        registered = db.register_device_token(
            token="caregiver-token-xyz", subject_type="caregiver",
            subject_id="cg_A", platform="ios",
        )
        self.assertTrue(registered["created"])
        self.assertEqual(
            [d["token"] for d in db.get_device_tokens("caregiver", "cg_A")],
            ["caregiver-token-xyz"],
        )

    def test_policy_helpers_fail_closed(self):
        self.assertTrue(can_access_patient({"role": "ADMIN"}, "patient_B"))
        self.assertTrue(can_access_patient({"role": "CLINICIAN"}, "patient_B"))
        self.assertFalse(can_access_patient({"role": "PATIENT", "sub": "user_a"},
                                            "patient_B"))
        self.assertFalse(can_access_patient({"role": "UNKNOWN", "sub": "x"},
                                            "patient_A"))
        self.assertIsNone(allowed_patient_ids({"role": "ADMIN"}))
        self.assertEqual(allowed_patient_ids({"role": "PATIENT", "sub": "user_a"}),
                         {"patient_A"})
        self.assertEqual(allowed_patient_ids({"role": "CAREGIVER",
                                              "sub": "user_cg_a"}), {"patient_A"})


class DemoAdherenceSeedingTest(unittest.TestCase):
    """30-day, idempotent demo adherence seeding."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        db_path = Path(self._tmp.name) / "seed.db"
        self.engine = create_engine(f"sqlite:///{db_path}")
        Base.metadata.create_all(self.engine)
        self._old_engine = db._engine
        self._old_factory = db._session_factory
        db._engine = self.engine
        db._session_factory = sessionmaker(
            bind=self.engine, expire_on_commit=False
        )

    def tearDown(self):
        db._engine = self._old_engine
        db._session_factory = self._old_factory
        self.engine.dispose()
        self._tmp.cleanup()

    def test_seeding_30_days_is_idempotent_with_one_missed_warfarin_dose(self):
        db.seed_demo_data_sqlalchemy()
        session = db.get_session()
        try:
            first_count = session.query(DoseEvent).filter(
                DoseEvent.patient_id == "patient_mrs_kulkarni_01"
            ).count()
            missed_first = session.query(DoseEvent).filter(
                DoseEvent.patient_id == "patient_mrs_kulkarni_01",
                DoseEvent.status == DoseStatus.MISSED,
            ).count()
        finally:
            session.close()

        self.assertEqual(first_count, 90)  # 30 days × 3 seeded doses
        self.assertEqual(missed_first, 1)

        db.seed_demo_data_sqlalchemy()
        session = db.get_session()
        try:
            second_count = session.query(DoseEvent).filter(
                DoseEvent.patient_id == "patient_mrs_kulkarni_01"
            ).count()
            missed_second = session.query(DoseEvent).filter(
                DoseEvent.patient_id == "patient_mrs_kulkarni_01",
                DoseEvent.status == DoseStatus.MISSED,
            ).count()
        finally:
            session.close()

        self.assertEqual(second_count, first_count)
        self.assertEqual(missed_second, 1)


if __name__ == "__main__":
    unittest.main()
