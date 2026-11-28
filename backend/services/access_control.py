"""
MedGuard AI — Patient-scoped authorization
=========================================
Central policy for deciding whether the current JWT user may read or write a
given patient's data. Routes still use ``@require_auth()`` to authenticate the
caller; these helpers add the per-record authorization layer on top of it.

Policy
------
* PATIENT   — only the patient record mapped to the JWT subject (``sub``),
              via ``Patient.user_id`` or directly by ``Patient.id``. The demo
              account ``demo@medguard.ai`` uses the id
              ``patient_mrs_kulkarni_01`` as both user and patient id.
* CAREGIVER — only patients linked to the caregiver mapped to the JWT subject
              via ``PatientCaregiverLink``.
* CLINICIAN / ADMIN — unrestricted (``None`` is returned by
              ``allowed_patient_ids`` to mean "all patients").

All database-backed checks are fail-closed: an unknown user, an unmapped
subject, or any other role denies access.
"""

from typing import Any, Dict, Optional, Set

from flask import jsonify

from services.sqlalchemy_service import (
    get_session, Patient, Caregiver, PatientCaregiverLink,
)

DEMO_PATIENT_ID = "patient_mrs_kulkarni_01"
UNRESTRICTED_ROLES = frozenset({"ADMIN", "CLINICIAN"})
# Legacy aliases accepted when a caller identifies the demo patient by a
# user-style id rather than by the patient row id.
PATIENT_ID_ALIASES = frozenset({
    "usr_demo_patient", "demo", "default", "me", "patient_self",
})


def _role_of(user_claims: Optional[Dict[str, Any]]) -> str:
    if not user_claims:
        return ""
    role = user_claims.get("role") or ""
    return str(getattr(role, "value", role)).strip().upper()


def _subject_of(user_claims: Optional[Dict[str, Any]]) -> str:
    if not user_claims:
        return ""
    return str(user_claims.get("sub") or user_claims.get("id") or "")


def find_patient(session, identifier: str) -> Optional[Patient]:
    """Resolve a patient row from a patient id, a user id, or a demo alias."""
    if not identifier:
        return None
    patient = session.query(Patient).filter(Patient.id == identifier).first()
    if patient:
        return patient
    patient = session.query(Patient).filter(Patient.user_id == identifier).first()
    if patient:
        return patient
    if identifier in PATIENT_ID_ALIASES:
        return session.query(Patient).filter(Patient.id == DEMO_PATIENT_ID).first()
    return None


def find_caregiver(session, identifier: str) -> Optional[Caregiver]:
    """Resolve a caregiver row from a caregiver id or a user id."""
    if not identifier:
        return None
    caregiver = session.query(Caregiver).filter(Caregiver.id == identifier).first()
    if caregiver:
        return caregiver
    return session.query(Caregiver).filter(Caregiver.user_id == identifier).first()


def allowed_patient_ids(
    user_claims: Optional[Dict[str, Any]], session=None
) -> Optional[Set[str]]:
    """Return accessible patient ids, or ``None`` when unrestricted.

    ``None`` means the caller's role (ADMIN / CLINICIAN) may access every
    patient; an empty set means the caller is authenticated but has no
    authorized patient records.
    """
    role = _role_of(user_claims)
    if role in UNRESTRICTED_ROLES:
        return None

    own_session = session is None
    sess = session or get_session()
    try:
        subject = _subject_of(user_claims)
        if role == "PATIENT":
            patient = find_patient(sess, subject)
            if patient:
                return {patient.id}
            if subject == DEMO_PATIENT_ID:
                # Keep the demo account usable even on a fresh/unseeded DB.
                return {DEMO_PATIENT_ID}
            return set()

        if role == "CAREGIVER":
            caregiver = find_caregiver(sess, subject)
            if not caregiver:
                return set()
            links = sess.query(PatientCaregiverLink).filter(
                PatientCaregiverLink.caregiver_id == caregiver.id
            ).all()
            return {link.patient_id for link in links}

        return set()
    finally:
        if own_session:
            sess.close()


def can_access_patient(
    user_claims: Optional[Dict[str, Any]], patient_id: str, session=None
) -> bool:
    """True when the JWT claims are allowed to access ``patient_id``."""
    allowed = allowed_patient_ids(user_claims, session=session)
    if allowed is None:
        return True
    if not patient_id:
        return False

    own_session = session is None
    sess = session or get_session()
    try:
        patient = find_patient(sess, patient_id)
        if patient:
            return patient.id in allowed
        # If the row does not exist, only a literal match against an already
        # authorized id can pass; the route will then return 404 as usual.
        return patient_id in allowed
    finally:
        if own_session:
            sess.close()


def can_access_caregiver(
    user_claims: Optional[Dict[str, Any]], caregiver_id: str, session=None
) -> bool:
    """Authorize reads of ``/api/caregivers/<id>/patients``.

    ADMIN / CLINICIAN: any caregiver. CAREGIVER: themselves. PATIENT: only a
    caregiver linked to that patient's own record.
    """
    role = _role_of(user_claims)
    if role in UNRESTRICTED_ROLES:
        return True
    if not caregiver_id:
        return False

    own_session = session is None
    sess = session or get_session()
    try:
        subject = _subject_of(user_claims)
        requested = find_caregiver(sess, caregiver_id)
        if not requested:
            return False

        if role == "CAREGIVER":
            caller = find_caregiver(sess, subject)
            return bool(caller and caller.id == requested.id)

        if role == "PATIENT":
            patient = find_patient(sess, subject)
            if not patient:
                return False
            return sess.query(PatientCaregiverLink).filter(
                PatientCaregiverLink.patient_id == patient.id,
                PatientCaregiverLink.caregiver_id == requested.id,
            ).count() > 0

        return False
    finally:
        if own_session:
            sess.close()


def forbidden_patient_access(patient_id: Optional[str] = None):
    """Consistent 403 response for patient-scoped authorization failures."""
    body: Dict[str, Any] = {
        "error": "Forbidden: you may not access this patient's data",
        "code": "PATIENT_ACCESS_DENIED",
    }
    if patient_id:
        body["patient_id"] = patient_id
    return jsonify(body), 403
