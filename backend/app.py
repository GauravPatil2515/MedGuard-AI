"""
MedGuard AI - Unified Backend Server (Flask + SSE + 21 CFR Part 11 Audit Trail)
===============================================================================
Regulatory-Grade Neuro-Symbolic Platform for Medication Safety & Adherence.

Features:
- Prescription Ingestion & Clinical Normalization
- Neuro-Symbolic Multi-Drug Safety Engine (Symbolic DDI + hERG Cardiotoxicity + 95% Conformal Bounds)
- Vernacular Audio Generator (Marathi / Hindi / English)
- 21 CFR Part 11 Tamper-Evident Hash-Chained Audit Trail
- Real-Time Server-Sent Events (SSE) Live Caregiver Escalation Dispatcher
- JWT Authentication with RBAC
- PostgreSQL/SQLAlchemy ORM
"""

import os
import sys
import json
import time
import queue
import uuid
import logging
import threading
from collections import deque
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

# Load environment variables from .env if present
try:
    from dotenv import load_dotenv
    _env_path = Path(__file__).resolve().parent.parent / ".env"
    if _env_path.exists():
        load_dotenv(_env_path)
except ImportError:
    # Manual fallback parser if python-dotenv not installed
    _env_path = Path(__file__).resolve().parent.parent / ".env"
    if _env_path.exists():
        with open(_env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())

from flask import Flask, request, jsonify, Response, g
from flask_cors import CORS

try:
    from flask_limiter import Limiter
    from flask_limiter.util import get_remote_address
    _HAS_LIMITER = True
except ImportError:  # limiter is optional at runtime; endpoints stay available
    Limiter = None
    get_remote_address = None
    _HAS_LIMITER = False

logger = logging.getLogger("medguard.app")

from services.drug_dictionary import DRUG_DATABASE, normalize_drug_name
from services.safety_engine import MultiDrugSafetyEngine
from services.rx_parser import PRESET_PRESCRIPTIONS, parse_prescription_text
from services.tts_service import generate_audio_base64, VERNACULAR_TRANSLATIONS
from services.audit_trail import AuditTrailService, GENESIS_HASH
from services.sqlalchemy_service import (
    init_database, get_session, get_patient, get_patients_for_caregiver,
    create_patient, create_caregiver, link_caregiver, get_patient_caregivers, get_caregiver_patients,
    create_schedule, get_patient_schedules, get_todays_schedule,
    log_dose_event, get_adherence_summary, save_safety_assessment, get_patient_safety_assessments,
    User, Patient, Caregiver, PatientCaregiverLink, MedicationSchedule, DoseEvent, SafetyAssessment,
    UserRole, CriticalityLevel, DoseStatus, _uid
)
from services.bottle_qr import sign_bottle_qr, verify_bottle_qr
from services.openfda_service import cross_reference_drugs
from services.risk_pipeline import run_full_pipeline, extract_drugs, check_interactions
from services.auth_service import (
    hash_password, verify_password, create_access_token, create_refresh_token,
    decode_token, require_auth, rotate_refresh_token, revoke_refresh_token,
    is_refresh_token_revoked, set_refresh_cookie, clear_refresh_cookie,
    refresh_token_from_request,
)
from services.access_control import (
    allowed_patient_ids, can_access_patient, can_access_caregiver,
    find_patient, find_caregiver, forbidden_patient_access,
)
from services.notification_service import NotificationService
from services.firebase_service import FirebaseRealtimeService
from services import redis_bus, analysis_cache
from models.db_models import init_db as init_sqlalchemy_db

app = Flask(__name__)
CORS(app)

# ── Request validation & rate limiting ───────────────────────────────────────
# Cap body size so a single request cannot exhaust worker memory (8 MB).
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes", "on")


def _rate_limit_enabled() -> bool:
    """Effective limiter setting: disabled by debug / TESTING environment."""
    if _env_flag("TESTING") or _env_flag("FLASK_DEBUG"):
        return False
    return bool(app.config.get("RATELIMIT_ENABLED", True))


# Pytest imports the app directly; keep limits out of the test suite as well.
app.config["RATELIMIT_ENABLED"] = not (
    _env_flag("TESTING") or _env_flag("FLASK_DEBUG") or "pytest" in sys.modules
)
app.config["RATELIMIT_DEFAULT"] = "300/hour"
app.config["RATELIMIT_STORAGE_URI"] = os.getenv("RATELIMIT_STORAGE_URI", "memory://")

if _HAS_LIMITER:
    limiter = Limiter(
        get_remote_address,
        app=app,
        default_limits=["300/hour"],
        storage_uri=app.config["RATELIMIT_STORAGE_URI"],
        enabled=app.config["RATELIMIT_ENABLED"],
    )

    def rate_limit(spec: str):
        return limiter.limit(spec)
else:
    limiter = None

    def rate_limit(spec: str):
        def noop(fn):
            return fn
        return noop


# Consistent JSON error responses for framework-level failures.
@app.errorhandler(400)
def _bad_request(error):
    return jsonify({
        "error": "Bad request", "code": "BAD_REQUEST",
        "message": getattr(error, "description", "Malformed request"),
    }), 400


@app.errorhandler(404)
def _not_found(error):
    return jsonify({"error": "Resource not found", "code": "NOT_FOUND"}), 404


@app.errorhandler(405)
def _method_not_allowed(error):
    return jsonify({"error": "Method not allowed", "code": "METHOD_NOT_ALLOWED"}), 405


@app.errorhandler(413)
def _payload_too_large(error):
    return jsonify({
        "error": "Request payload exceeds the 8 MB limit",
        "code": "PAYLOAD_TOO_LARGE",
    }), 413


@app.errorhandler(429)
def _too_many_requests(error):
    return jsonify({
        "error": "Rate limit exceeded", "code": "RATE_LIMIT_EXCEEDED",
        "message": getattr(error, "description", "Too many requests"),
    }), 429


@app.errorhandler(500)
def _internal_error(error):
    app.logger.exception("Unhandled backend error")
    return jsonify({"error": "Internal server error", "code": "INTERNAL_ERROR"}), 500


# Initialize Core Services
DB_PATH = Path(__file__).resolve().parent / "medguard_audit.db"
audit_service = AuditTrailService(db_path=DB_PATH)
safety_engine = MultiDrugSafetyEngine()
notification_service = NotificationService()
firebase_service = FirebaseRealtimeService()

# Initialize SQLAlchemy database
try:

    init_database()
    init_sqlalchemy_db()
except Exception as e:
    app.logger.warning(f"Database init warning: {e}")


# Thread-safe event queue list for live caregiver SSE broadcasts
caregiver_event_queues: List[queue.Queue] = []
caregiver_queues_lock = threading.RLock()


def broadcast_caregiver_alert(alert_data: Dict[str, Any]):
    """Broadcast an alert to local SSE queues and across processes via Redis.

    Local delivery is always attempted first/simultaneously so Redis being
    down never prevents a connected caregiver from receiving the alert. An
    event id lets the SSE stream de-duplicate the local and Redis copies.
    """
    envelope = dict(alert_data)
    envelope.setdefault("_event_id", uuid.uuid4().hex)
    try:
        redis_bus.publish_alert(envelope)
    except Exception as exc:
        app.logger.warning(f"Redis alert publish skipped: {exc}")

    dead_queues = []
    with caregiver_queues_lock:
        for q in list(caregiver_event_queues):
            try:
                q.put_nowait(envelope)
            except Exception:
                dead_queues.append(q)
        for dq in dead_queues:
            if dq in caregiver_event_queues:
                caregiver_event_queues.remove(dq)


def extract_primary_herg(report: Dict[str, Any]) -> Dict[str, Any]:
    """Extract the highest-risk hERG probability + conformal bounds from a safety report.

    The orchestrator exposes these at the top level; older report shapes are handled
    here so persistence never writes NULLs when a molecular profile was computed.
    """
    if not report:
        return {}
    if report.get("herg_probability") is not None:
        return {
            "probability": report.get("herg_probability"),
            "conformal_lower": report.get("conformal_lower"),
            "conformal_upper": report.get("conformal_upper"),
        }

    best = None
    for drug in report.get("drugs", []) or []:
        herg = (drug.get("toxicity_profile") or {}).get("herg") or {}
        if herg.get("probability") is not None:
            if best is None or float(herg["probability"]) > float(best.get("probability") or 0):
                best = herg
    if best is None:
        for drug in report.get("drugs", []) or []:
            card = drug.get("cardiotox") or {}
            if card.get("probability") is not None:
                ci = card.get("conformal_ci_95") or [None, None]
                return {
                    "probability": card.get("probability"),
                    "conformal_lower": ci[0] if len(ci) > 0 else None,
                    "conformal_upper": ci[1] if len(ci) > 1 else None,
                }
    if best is None:
        return {}
    ci = best.get("confidence_interval") or {}
    return {
        "probability": best.get("probability"),
        "conformal_lower": ci.get("lower"),
        "conformal_upper": ci.get("upper"),
    }


@app.route("/api/health", methods=["GET"])
def health_check():
    has_herg = False
    has_tox21 = False
    has_clintox = False
    has_bbbp = False
    if safety_engine.tox_engine:
        has_herg = safety_engine.tox_engine.herg_model is not None
        has_tox21 = safety_engine.tox_engine.tox21_model is not None
        has_clintox = safety_engine.tox_engine.clintox_model is not None
        has_bbbp = safety_engine.tox_engine.bbbp_model is not None

    return jsonify({
        "status": "healthy",
        "service": "MedGuard AI",
        "models": {
            "herg_rf_model": has_herg,
            "tox21_gnn": has_tox21,
            "clintox_gnn": has_clintox,
            "bbbp_gnn": has_bbbp,
            "conformal_predictor": True,
            "audit_trail_wal": True
        }
    })


@app.route("/api/auth/register", methods=["POST"])
@rate_limit("20/minute")
def register():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")
    role = data.get("role", "PATIENT").upper()
    full_name = data.get("full_name") or email.split("@")[0] if email else "User"

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    from services.sqlalchemy_service import get_session, User, create_patient, create_caregiver
    session = get_session()
    try:
        # Check if user already exists
        existing = session.query(User).filter(User.email == email).first()
        if existing:
            return jsonify({"error": "User already exists"}), 400

        user_id = _uid()
        pwd_hash = hash_password(password)
        
        user = User(
            id=user_id,
            email=email,
            password_hash=pwd_hash,
            role=UserRole(role),
            full_name=full_name,
            phone=data.get("phone", "")
        )
        session.add(user)
        session.commit()

# If registering as patient, create baseline patient profile
        if role == "PATIENT":
            create_patient(name=full_name, age=data.get("age", 65), diagnosis=data.get("diagnosis", "Hypertension"), user_id=user_id)
        elif role == "CAREGIVER":
            create_caregiver(name=full_name, phone=data.get("phone", ""), email=email, relation=data.get("relation", "Family"), user_id=user_id)

        access_token = create_access_token(user_id, role, email)
        refresh_token = create_refresh_token(user_id)

        audit_service.log_event(
            action="USER_REGISTERED",
            user_id=user_id,
            resource_type="user",
            details={"email": email, "role": role, "name": full_name}
        )

        resp = jsonify({
            "message": "User registered successfully",
            "user": {"id": user_id, "email": email, "role": role, "full_name": full_name},
            "access_token": access_token,
            "refresh_token": refresh_token
        })
        set_refresh_cookie(resp, refresh_token)
        return resp, 201
    except Exception as e:
        session.rollback()
        return jsonify({"error": f"Registration failed: {str(e)}"}), 400
    finally:
        session.close()


@app.route("/api/auth/login", methods=["POST"])
@rate_limit("20/minute")
def login():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    from services.sqlalchemy_service import get_session, User
    session = get_session()
    try:
        # Priority check for instant demo logins
        if email == "demo@medguard.ai" and password == "MedGuard2026!":
            demo_uid = "patient_mrs_kulkarni_01"
            access_token = create_access_token(demo_uid, "PATIENT", email)
            refresh_token = create_refresh_token(demo_uid)
            resp = jsonify({
                "user": {
                    "id": demo_uid,
                    "patient_id": demo_uid,
                    "email": email,
                    "role": "PATIENT",
                    "full_name": "Mrs. Sumitra Kulkarni"
                },
                "access_token": access_token,
                "refresh_token": refresh_token
            })
            set_refresh_cookie(resp, refresh_token)
            return resp
        elif email == "admin@medguard.ai" and password == "MedGuard2026!":
            admin_uid = "usr_demo_admin"
            access_token = create_access_token(admin_uid, "ADMIN", email)
            refresh_token = create_refresh_token(admin_uid)
            resp = jsonify({
                "user": {
                    "id": admin_uid,
                    "email": email,
                    "role": "ADMIN",
                    "full_name": "Clinical Pharmacist"
                },
                "access_token": access_token,
                "refresh_token": refresh_token
            })
            set_refresh_cookie(resp, refresh_token)
            return resp
        elif email == "caregiver@medguard.ai" and password == "MedGuard2026!":
            cg_uid = "cg_rahul_01"
            access_token = create_access_token(cg_uid, "CAREGIVER", email)
            refresh_token = create_refresh_token(cg_uid)
            resp = jsonify({
                "user": {
                    "id": cg_uid,
                    "patient_id": "patient_mrs_kulkarni_01",
                    "email": email,
                    "role": "CAREGIVER",
                    "full_name": "Rahul Kulkarni (Caregiver)"
                },
                "access_token": access_token,
                "refresh_token": refresh_token
            })
            set_refresh_cookie(resp, refresh_token)
            return resp

        user = session.query(User).filter(User.email == email).first()
        if not user:
            return jsonify({"error": "Invalid email or credentials"}), 401

        if not verify_password(user.password_hash, password):
            return jsonify({"error": "Invalid email or credentials"}), 401

        user_id = user.id
        role = user.role.value
        access_token = create_access_token(user_id, role, email)
        refresh_token = create_refresh_token(user_id)

        audit_service.log_event(
            action="USER_LOGIN",
            user_id=user_id,
            resource_type="user",
            details={"email": email, "role": role}
        )

        resp = jsonify({
            "user": {"id": user_id, "email": email, "role": role, "full_name": user.full_name},
            "access_token": access_token,
            "refresh_token": refresh_token
        })
        set_refresh_cookie(resp, refresh_token)
        return resp
    finally:
        session.close()


@app.route("/api/auth/me", methods=["GET"])
@require_auth()
def get_current_user_profile():
    from flask import g
    user_info = g.get("current_user", {})
    uid = user_info.get("sub") or user_info.get("id") or "patient_mrs_kulkarni_01"
    enriched_user = {
        **user_info,
        "id": uid,
        "patient_id": uid,
        "full_name": user_info.get("full_name") or ("Mrs. Sumitra Kulkarni" if uid == "patient_mrs_kulkarni_01" else "Clinical Pharmacist" if uid == "usr_demo_admin" else "User")
    }
    return jsonify({"authenticated": True, "user": enriched_user})


@app.route("/api/auth/refresh", methods=["POST"])
@rate_limit("20/minute")
def refresh_token_endpoint():
    # Body token keeps the existing frontend flow intact; cookies are also
    # accepted so browser clients can use the HttpOnly refresh cookie.
    token = refresh_token_from_request()
    if not token:
        return jsonify({"error": "Missing refresh_token"}), 400

    claims = decode_token(token)
    if not claims or claims.get("type") != "refresh" or is_refresh_token_revoked(token):
        resp = jsonify({"error": "Invalid or expired refresh token"})
        clear_refresh_cookie(resp)
        return resp, 401

    # One-time use: presenting the same token again must fail.
    new_refresh = rotate_refresh_token(token)
    if not new_refresh:
        resp = jsonify({"error": "Invalid or expired refresh token"})
        clear_refresh_cookie(resp)
        return resp, 401

    def respond(new_access: str, user_payload: Optional[Dict[str, Any]] = None):
        body: Dict[str, Any] = {
            "access_token": new_access, "refresh_token": new_refresh
        }
        if user_payload:
            body["user"] = user_payload
        resp = jsonify(body)
        set_refresh_cookie(resp, new_refresh)
        return resp

    user_id = claims.get("sub")
    session = get_session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            # Handle demo user IDs gracefully
            if user_id == "patient_mrs_kulkarni_01":
                return respond(create_access_token(user_id, "PATIENT", "demo@medguard.ai"))
            elif user_id == "usr_demo_admin":
                return respond(create_access_token(user_id, "ADMIN", "admin@medguard.ai"))
            elif user_id == "cg_rahul_01":
                return respond(create_access_token(user_id, "CAREGIVER", "caregiver@medguard.ai"))
            return jsonify({"error": "User not found"}), 404

        role_str = user.role.value if hasattr(user.role, "value") else str(user.role)
        return respond(create_access_token(user.id, role_str, user.email), {
            "id": user.id,
            "email": user.email,
            "role": role_str,
            "full_name": user.full_name,
        })
    finally:
        session.close()


@app.route("/api/auth/logout", methods=["POST"])
@rate_limit("20/minute")
def logout():
    """Revoke the presented refresh token and clear the browser cookie."""
    token = refresh_token_from_request()
    revoked = revoke_refresh_token(token) if token else False
    resp = jsonify({
        "success": True,
        "refresh_token_revoked": bool(revoked),
    })
    clear_refresh_cookie(resp)
    return resp


@app.route("/api/rx/presets", methods=["GET"])
def get_presets():
    return jsonify({
        "presets": [
            {
                "id": k,
                "patient_name": v["patient_name"],
                "age": v["age"],
                "diagnosis": v["diagnosis"],
                "drug_count": len(v["medications"])
            }
            for k, v in PRESET_PRESCRIPTIONS.items()
        ]
    })


@app.route("/api/rx/preset/<preset_id>", methods=["GET"])
def load_preset(preset_id: str):
    if preset_id not in PRESET_PRESCRIPTIONS:
        return jsonify({"error": "Preset not found"}), 404
    preset = PRESET_PRESCRIPTIONS[preset_id]
    
    # Automatically execute safety analysis
    drug_names = [m["raw_name"] for m in preset["medications"]]
    safety_report = safety_engine.analyze_regimen(drug_names)
    
    return jsonify({
        "prescription": preset,
        "safety_analysis": safety_report
    })


@app.route("/api/rx/scan", methods=["POST"])
@rate_limit("30/minute")
def scan_prescription():
    """Parses uploaded prescription image or transcribed text and runs risk analysis."""
    data = request.get_json(silent=True) or {}
    raw_text = data.get("raw_text") or request.form.get("raw_text")
    if raw_text and not isinstance(raw_text, str):
        return jsonify({"error": "raw_text must be a string", "code": "INVALID_REQUEST"}), 400
    if raw_text and len(raw_text) > 20_000:
        return jsonify({"error": "raw_text is too long", "code": "INVALID_REQUEST"}), 400
    patient_id = data.get("patient_id", "patient_mrs_kulkarni_01")
    prescription_id = data.get("prescription_id", f"rx_{int(time.time())}")

    # Validate a cryptographically signed SAFE CAP+ bottle QR when one is supplied.
    qr_payload = data.get("qr_data")
    qr_verification = verify_bottle_qr(qr_payload) if qr_payload else {
        "valid": False, "status": "NO_QR_SUPPLIED"
    }
    if qr_verification.get("status") == "INVALID_SIGNATURE":
        return jsonify({
            "error": "Bottle QR signature verification failed",
            "qr_verification": qr_verification
        }), 403

    if raw_text:
        extracted_drugs = parse_prescription_text(raw_text)
        text_for_risk = raw_text
    else:
        # Default to Mrs. Kulkarni's prescription for guaranteed live demo stability
        extracted_drugs = PRESET_PRESCRIPTIONS["mrs_kulkarni_cardiac"]["medications"]
        text_for_risk = " ".join([m["raw_name"] for m in extracted_drugs])
    
    drug_names = [d["raw_name"] for d in extracted_drugs]
    patient_context = data.get("patient_context")
    safety_report, safety_cache_hit = analysis_cache.get_or_compute(
        drug_names, patient_context,
        lambda: safety_engine.analyze_regimen(
            drug_names, patient_context=patient_context
        ),
    )

    # Secondary ML Risk Analysis Pipeline
    risk_analysis = run_full_pipeline(text_for_risk, patient_context=patient_context)
    
    # Persist risk analysis into database
    try:
        max_severity = "SAFE"
        for inter in risk_analysis.get("interactions", []):
            if inter.get("risk_label") == "Major":
                max_severity = "Major"
                break
            elif inter.get("risk_label") == "Moderate" and max_severity != "Major":
                max_severity = "Moderate"

        from services.sqlalchemy_service import save_safety_assessment
        herg_info = extract_primary_herg(safety_report)
        save_safety_assessment(
            patient_id=patient_id,
            drugs_analyzed=drug_names,
            overall_status=max_severity,
            interaction_count=len(risk_analysis.get("interactions", [])),
            herg_cardiotox_prob=herg_info.get("probability"),
            conformal_lower=herg_info.get("conformal_lower"),
            conformal_upper=herg_info.get("conformal_upper"),
            details=risk_analysis
        )
    except Exception as e:
        app.logger.warning(f"Failed to persist safety assessment: {e}")

    # If any interaction is Major or Moderate, broadcast alert to patient & caregiver stream
    if risk_analysis.get("needs_review"):
        caregivers = get_patient_caregivers(patient_id)
        broadcast_caregiver_alert({
            "type": "PRESCRIPTION_RISK_ALERT",
            "patient_id": patient_id,
            "prescription_id": prescription_id,
            "needs_review": True,
            "max_severity": max_severity,
            "interactions": risk_analysis.get("interactions", []),
            "caregivers_notified": [c.get("name") for c in caregivers],
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "action_required": "High-risk medication interaction flagged. Physician & Caregiver review required before administration."
        })

    return jsonify({
        "extracted_medications": extracted_drugs,
        "safety_analysis": safety_report,
        "risk_analysis": risk_analysis,
        "qr_verification": qr_verification,
        "cache_hit": safety_cache_hit,
    })


@app.route("/api/safety/analyze", methods=["POST"])
@rate_limit("30/minute")
def analyze_safety():
    data = request.get_json(silent=True) or {}
    medications = _validated_medications(data.get("medications", []))
    if medications is None:
        return jsonify({
            "error": "medications must be a list of at most 50 drug names",
            "code": "INVALID_REQUEST",
        }), 400
    patient_context = data.get("patient_context")
    if patient_context is not None and not isinstance(patient_context, dict):
        return jsonify({
            "error": "patient_context must be an object",
            "code": "INVALID_REQUEST",
        }), 400

    cache_key = analysis_cache.make_cache_key(medications, patient_context)
    cached = analysis_cache.get_cached(cache_key)
    if cached is not None:
        cached["cache_hit"] = True
        return jsonify(cached)

    report = safety_engine.analyze_regimen(
        medications, patient_context=patient_context
    )
    analysis_cache.cache_report(cache_key, report)
    result = dict(report)
    result["cache_hit"] = False
    return jsonify(result)


def _validated_medications(value: Any, max_items: int = 50) -> Optional[List[str]]:
    """Return a clean drug-name list, or ``None`` for an invalid payload."""
    if value is None:
        return []
    if not isinstance(value, list):
        return None
    cleaned: List[str] = []
    for item in value:
        if not isinstance(item, str):
            return None
        name = item.strip()
        if name:
            cleaned.append(name)
        if len(cleaned) > max_items:
            return None
    return cleaned


@app.route("/api/tts/audio", methods=["GET"])
def get_vernacular_audio():
    warning_type = request.args.get("warning_type", "warfarin_bleeding_warning")
    lang = request.args.get("lang", "mr")
    
    text = VERNACULAR_TRANSLATIONS.get(warning_type, {}).get(lang)
    if not text:
        text = "सावधान: कृपया औषधे वेळेवर घ्या." if lang == "mr" else "Warning: Take medications on time."
    
    audio_res = generate_audio_base64(text, lang=lang)
    return jsonify(audio_res)


@app.route("/api/adherence/log", methods=["POST"])
@require_auth()
def log_adherence_dose():
    """
    Logs medication adherence to 21 CFR Part 11 cryptographic ledger.
    If a HIGH-CRITICALITY dose is MISSED, immediately broadcasts real-time alert to caregivers!
    """
    data = request.get_json() or {}
    patient_id = data.get("patient_id", "patient_mrs_kulkarni_01")
    drug_name = data.get("drug_name", "Unknown Medication")
    dosage = data.get("dosage", "1 dose")
    status = data.get("status", "TAKEN")  # "TAKEN", "MISSED", "SKIPPED"
    verification_type = data.get("verification_type", "1-CLICK")
    criticality = data.get("criticality", "MEDIUM")
    user_id = data.get("user_id", "patient_self")

    if not can_access_patient(g.current_user, patient_id):
        return forbidden_patient_access(patient_id)

    is_critical_miss = (status == "MISSED" and criticality == "HIGH")

    # Record to immutable audit trail
    record = audit_service.log_event(
        action="ADHERENCE_DOSE_RECORD",
        user_id=user_id,
        resource_type="medication",
        molecule_name=drug_name,
        details={
            "patient_id": patient_id,
            "drug_name": drug_name,
            "dosage": dosage,
            "status": status,
            "verification_type": verification_type,
            "criticality": criticality,
            "is_critical_miss": is_critical_miss
        }
    )

    # Also log to dose_events table using SQLAlchemy
    try:
        from services.sqlalchemy_service import log_dose_event, get_patient_schedules, DoseStatus
        session = get_session()
        try:
            # Find matching schedule
            schedules = session.query(MedicationSchedule).filter(
                MedicationSchedule.patient_id == patient_id,
                MedicationSchedule.brand_name == drug_name,
                MedicationSchedule.is_active == True
            ).all()
            
            if schedules:
                schedule_id = schedules[0].id
                log_dose_event(
                    patient_id=patient_id,
                    schedule_id=schedule_id,
                    drug_name=drug_name,
                    scheduled_time=time.strftime("%Y-%m-%dT%H:%M:%S"),
                    status=DoseStatus(status),
                    verification_method=verification_type
                )
        finally:
            session.close()
    except Exception as e:
        app.logger.warning(f"Failed to log dose event to SQLAlchemy: {e}")

    # Synchronize to Firebase Realtime Database
    try:
        firebase_service.update_patient_status(patient_id, {
            "last_drug": drug_name,
            "last_status": status,
            "verification_type": verification_type,
            "criticality": criticality
        })
    except Exception as e:
        app.logger.warning(f"Firebase status sync notice: {e}")

    # Broadcast to all connected caregivers if critical missed dose
    if is_critical_miss:
        alert_payload = {
            "type": "CRITICAL_MISSED_DOSE_ALERT",
            "patient_id": patient_id,
            "drug_name": drug_name,
            "dosage": dosage,
            "criticality": criticality,
            "timestamp": record["timestamp"],
            "action_required": "Immediate caregiver phone call / in-person check recommended.",
            "audit_hash": record["record_hash"]
        }
        broadcast_caregiver_alert(alert_payload)
        notification_service.send_caregiver_push(
            caregiver_id="caregiver_primary",
            patient_name=patient_id,
            drug_name=drug_name,
            criticality=criticality
        )
        # Push instant alert banner to Firebase RTDB for caregiver mobile/web listeners
        try:
            firebase_service.push_caregiver_alert(patient_id, alert_payload)
        except Exception as e:
            app.logger.warning(f"Firebase caregiver alert push notice: {e}")


    return jsonify({
        "success": True,
        "entry_id": record["id"],
        "timestamp": record["timestamp"],
        "current_hash": record["record_hash"],
        "critical_alert_triggered": is_critical_miss
    })


@app.route("/api/audit/trail", methods=["GET"])
def get_audit_trail():
    """Returns tamper-evident audit records from SQLite WAL."""
    trail_data = audit_service.get_trail(limit=50)
    return jsonify({
        "total_records": trail_data["total"],
        "genesis_hash": GENESIS_HASH,
        "records": trail_data["records"]
    })


@app.route("/api/audit/verify", methods=["GET"])
def verify_audit_trail():
    """Cryptographically verifies 21 CFR Part 11 SHA-256 hash chaining and HMAC integrity."""
    result = audit_service.verify_integrity()
    return jsonify(result)


@app.route("/api/caregiver/stream")
def caregiver_sse_stream():
    """Server-Sent Events (SSE) stream for real-time caregiver alerts.

    Local queues and Redis pub/sub are merged into one thread-safe queue. If
    Redis is down the bridge simply exits and the local-only path keeps
    working. Both paths carry the same ``_event_id`` so a single alert is not
    delivered twice to a client attached to this worker.
    """
    # Bind container/lock locally so generator cleanup still works if a
    # client disconnects during interpreter shutdown.
    queues = caregiver_event_queues
    queues_lock = caregiver_queues_lock

    def event_stream():
        client_queue = queue.Queue(maxsize=64)
        stop_event = threading.Event()
        with queues_lock:
            queues.append(client_queue)

        def redis_bridge():
            # Re-subscribe with a small backoff; exits promptly on disconnect.
            while not stop_event.is_set():
                try:
                    for payload in redis_bus.alert_listener(
                        timeout=1.0, stop_event=stop_event
                    ):
                        if stop_event.is_set():
                            break
                        try:
                            client_queue.put_nowait(payload)
                        except queue.Full:
                            pass
                except Exception as exc:
                    app.logger.warning(f"SSE Redis bridge stopped: {exc}")
                if stop_event.is_set():
                    break
                stop_event.wait(5.0)

        bridge_thread = threading.Thread(
            target=redis_bridge, name="caregiver-redis-bridge", daemon=True
        )
        bridge_thread.start()

        seen_event_ids = deque(maxlen=256)
        # Keep the existing CONNECTED handshake event.
        yield f"data: {json.dumps({'type': 'CONNECTED', 'message': 'Caregiver live telemetry stream active'})}\n\n"

        try:
            while True:
                try:
                    alert = client_queue.get(timeout=20.0)
                except queue.Empty:
                    # 20s keepalive heartbeat
                    yield ": heartbeat\n\n"
                    continue
                if not isinstance(alert, dict):
                    continue
                alert = dict(alert)  # never mutate the shared local envelope
                event_id = alert.pop("_event_id", None)
                if event_id:
                    if event_id in seen_event_ids:
                        continue
                    seen_event_ids.append(event_id)
                yield f"data: {json.dumps(alert, default=str)}\n\n"
        finally:
            stop_event.set()
            with queues_lock:
                if client_queue in queues:
                    queues.remove(client_queue)

    resp = Response(event_stream(), mimetype="text/event-stream")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["X-Accel-Buffering"] = "no"
    resp.headers["Access-Control-Allow-Origin"] = "*"
    return resp


# Copilot & OCR Services
from services.copilot_agent import MedGuardCopilotAgent
from services.ocr_pipeline import extract_prescription_entities, parse_image_ocr

copilot_agent = MedGuardCopilotAgent(safety_engine=safety_engine)


@app.route("/api/copilot/chat", methods=["POST"])
@rate_limit("30/minute")
def copilot_chat():
    """
    Agentic Copilot query evaluator with Neuro-Symbolic clinical reasoning
    and cross-regimen clash detection.
    """
    data = request.get_json() or {}
    message = data.get("message", "")
    current_regimen = data.get("current_regimen", [])

    if not message:
        return jsonify({"error": "No query message provided"}), 400

    try:
        result = copilot_agent.process_message(message, current_regimen)
        is_critical = result.get("safety_status") == "CRITICAL"
        return jsonify({
            "status": "success",
            "clash_detected": is_critical or result.get("safety_status") == "HIGH",
            "reply": result.get("assistant_reply", ""),
            "safety_status": result.get("safety_status"),
            "interactions": result.get("interactions", []),
            "molecular_warnings": result.get("molecular_warnings", []),
            "recommendation": result.get("recommended_action")
        }), 200
    except Exception as e:
        logger.error(f"Copilot inference exception: {e}")
        return jsonify({
            "status": "error",
            "reply": "MedGuard AI Copilot: Consult your prescribing clinician before altering doses or introducing concurrent OTC medications."
        }), 200


@app.route("/api/rx/ocr", methods=["POST"])
@rate_limit("30/minute")
def ocr_prescription():
    """
    Fallback server-side Prescription entity extractor & OCR parser.
    Accepts raw text or image hints and maps to verified clinical brands.
    """
    data = request.get_json() or {}
    image_data = data.get("image_data", "")
    raw_text = data.get("raw_text", "")

    # Real image ingestion: decode the uploaded image and run the layered OCR
    # pipeline (Gemini Vision → Tesseract → honest no-text failure).
    if not raw_text and image_data:
        import base64
        try:
            encoded = image_data.split(",", 1)[-1] if image_data.startswith("data:") else image_data
            image_bytes = base64.b64decode(encoded)
            parsed = parse_image_ocr(image_bytes)
            if not parsed.get("count"):
                return jsonify({
                    "status": "no_text_extracted",
                    "extracted_drugs": [],
                    "count": 0,
                    "message": parsed.get("message", "No medications could be read from this image."),
                }), 422
            return jsonify({
                "status": "success",
                "raw_text": parsed.get("raw_text", ""),
                "extracted_drugs": parsed.get("extracted_drugs", []),
                "count": parsed.get("count", 0),
                "ocr_engine": parsed.get("ocr_engine", "unknown"),
                "parsed": parsed,
            }), 200
        except Exception as e:
            logger.warning(f"Image OCR ingestion failed: {e}")
            return jsonify({"status": "error", "message": "Could not decode the supplied image."}), 400

    if raw_text:
        parsed = extract_prescription_entities(raw_text)
        # Flatten response — expose extracted_drugs and count at root level
        # so all frontend consumers (ScannerView, riskPipeline) can read
        # d.extracted_drugs and d.count without nested key lookup.
        return jsonify({
            "status": "success",
            "raw_text": raw_text,
            "extracted_drugs": parsed.get("extracted_drugs", []),
            "count": parsed.get("count", 0),
            "parsed": parsed  # kept for backward-compat
        }), 200

    return jsonify({
        "status": "error",
        "message": "No prescription image or text supplied."
    }), 400


@app.route("/api/caregiver/notify-risk", methods=["POST"])
def api_notify_risk():
    """
    Opaque non-PII risk escalation dispatch.
    Transmits only status signals (e.g. 'NEEDS_REVIEW') without prescription text or PII.
    """
    data = request.get_json() or {}
    patient_id = data.get("patient_id", "patient_mrs_kulkarni_01")
    severity = data.get("max_severity", "Moderate")

    caregivers = get_patient_caregivers(patient_id)
    broadcast_caregiver_alert({
        "type": "PRESCRIPTION_RISK_ALERT",
        "patient_id": patient_id,
        "needs_review": True,
        "max_severity": severity,
        "caregivers_notified": [c.get("name") for c in caregivers],
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "action_required": "High-risk prescription interaction flagged in client-side check. Caregiver consultation recommended."
    })
    return jsonify({"success": True, "alert_dispatched": True})


# ── Caregiver & Patient Coordination Endpoints ─────────────────────────────────

@app.route("/api/patients", methods=["POST"])
@require_auth()
def api_create_patient():
    data = request.get_json() or {}
    name = data.get("name")
    if not name:
        return jsonify({"error": "Patient name is required"}), 400
    res = create_patient(
        name=name,
        age=int(data.get("age", 0)),
        diagnosis=data.get("diagnosis", ""),
        phone=data.get("phone", "")
    )
    return jsonify(res), 201


@app.route("/api/patients/<patient_id>", methods=["GET"])
@require_auth()
def api_get_patient(patient_id: str):
    if not can_access_patient(g.current_user, patient_id):
        return forbidden_patient_access(patient_id)

    from services.sqlalchemy_service import get_session, Patient
    session = get_session()
    try:
        # Try to find by patient ID first, then by user_id
        patient = session.query(Patient).filter(Patient.id == patient_id).first()
        if not patient:
            patient = session.query(Patient).filter(Patient.user_id == patient_id).first()
        if not patient:
            return jsonify({"error": "Patient not found"}), 404
        return jsonify({
            "id": patient.id,
            "user_id": patient.user_id,
            "name": patient.name,
            "age": patient.age,
            "diagnosis": patient.diagnosis,
            "phone": patient.phone,
            "preferred_language": patient.preferred_language,
            "emergency_contact": patient.emergency_contact,
            "created_at": patient.created_at.isoformat() if patient.created_at else None
        })
    finally:
        session.close()


@app.route("/api/caregivers", methods=["POST"])
@require_auth()
def api_create_caregiver():
    data = request.get_json() or {}
    name = data.get("name")
    phone = data.get("phone", "")
    relation = data.get("relation", "Family")
    if not name:
        return jsonify({"error": "Caregiver name is required"}), 400
    res = create_caregiver(
        name=name,
        phone=phone,
        relation=relation,
        email=data.get("email", "")
    )
    return jsonify(res), 201


@app.route("/api/caregivers/link", methods=["POST"])
@require_auth()
def api_link_caregiver():
    data = request.get_json() or {}
    patient_id = data.get("patient_id")
    caregiver_id = data.get("caregiver_id")
    access_level = data.get("access_level", "READ")
    if not patient_id or not caregiver_id:
        return jsonify({"error": "patient_id and caregiver_id required"}), 400
    res = link_caregiver(patient_id, caregiver_id, access_level)
    return jsonify(res)


@app.route("/api/patients/<patient_id>/caregivers", methods=["GET"])
@require_auth()
def api_patient_caregivers(patient_id: str):
    if not can_access_patient(g.current_user, patient_id):
        return forbidden_patient_access(patient_id)
    res = get_patient_caregivers(patient_id)
    return jsonify(res)


@app.route("/api/caregivers/<caregiver_id>/patients", methods=["GET"])
@require_auth()
def api_caregiver_patients(caregiver_id: str):
    if not can_access_caregiver(g.current_user, caregiver_id):
        return jsonify({
            "error": "Forbidden: you may not access this caregiver's patient list",
            "code": "CAREGIVER_ACCESS_DENIED",
        }), 403
    res = get_caregiver_patients(caregiver_id)
    return jsonify(res)


# ── Medication Schedule & Adherence Endpoints ─────────────────────────────────

@app.route("/api/schedules", methods=["POST"])
@require_auth()
def api_create_schedule():
    data = request.get_json() or {}
    # Accept either patient_id or user_id
    patient_id = data.get("patient_id")
    user_id = data.get("user_id")
    
    if not patient_id and not user_id:
        return jsonify({"error": "patient_id or user_id is required"}), 400
    
    drug_name = data.get("drug_name")
    if not drug_name:
        return jsonify({"error": "drug_name is required"}), 400
    
    from services.sqlalchemy_service import get_session, create_schedule

    # If user_id provided, find the patient (id, user_id or demo alias)
    if user_id and not patient_id:
        session = get_session()
        try:
            patient = find_patient(session, user_id)
            if patient:
                patient_id = patient.id
        finally:
            session.close()
    
    if not patient_id:
        return jsonify({"error": "Patient not found"}), 404

    if not can_access_patient(g.current_user, patient_id):
        return forbidden_patient_access(patient_id)

    res = create_schedule(
        patient_id=patient_id,
        drug_name=drug_name,
        generic_name=data.get("generic_name", drug_name),
        dosage=data.get("dosage", "1 tab"),
        frequency=data.get("frequency", "OD"),
        start_date=data.get("start_date"),
        duration_days=int(data.get("duration_days", 30)),
        meal_timing=data.get("meal_timing", "any"),
        notes=data.get("notes", "")
    )
    return jsonify(res), 201


@app.route("/api/patients/<patient_id>/schedules", methods=["GET"])
@require_auth()
def api_get_patient_schedules(patient_id: str):
    if not can_access_patient(g.current_user, patient_id):
        return forbidden_patient_access(patient_id)
    res = get_patient_schedules(patient_id)
    return jsonify(res)


@app.route("/api/patients/<patient_id>/schedule/today", methods=["GET"])
@require_auth()
def api_get_todays_schedule(patient_id: str):
    if not can_access_patient(g.current_user, patient_id):
        return forbidden_patient_access(patient_id)
    res = get_todays_schedule(patient_id)
    return jsonify(res)


@app.route("/api/schedules/dose", methods=["POST"])
@require_auth()
def api_log_dose():
    data = request.get_json() or {}
    patient_id = data.get("patient_id", "patient_mrs_kulkarni_01")
    schedule_id = data.get("schedule_id", "")
    drug_name = data.get("drug_name", "Medication")
    scheduled_time = data.get("scheduled_time", time.strftime("%Y-%m-%dT%H:%M:%S"))
    status = data.get("status", "TAKEN")
    missed_reason = data.get("missed_reason", "")
    criticality = data.get("criticality", "MEDIUM")

    if not can_access_patient(g.current_user, patient_id):
        return forbidden_patient_access(patient_id)

    event = log_dose_event(
        patient_id=patient_id,
        schedule_id=schedule_id if schedule_id else None,  # NULL when no FK to satisfy
        drug_name=drug_name,
        scheduled_time=scheduled_time,
        status=status,
        missed_reason=missed_reason
    )

    # Immutable Audit Log
    record = audit_service.log_event(
        action="SCHEDULED_DOSE_RECORD",
        user_id=f"patient:{patient_id}",
        resource_type="medication",
        molecule_name=drug_name,
        details={
            "patient_id": patient_id,
            "schedule_id": schedule_id,
            "drug_name": drug_name,
            "scheduled_time": scheduled_time,
            "status": status,
            "missed_reason": missed_reason,
            "criticality": criticality
        }
    )

    # Synchronize to Firebase Realtime Database
    try:
        firebase_service.update_patient_status(patient_id, {
            "last_drug": drug_name,
            "last_status": status,
            "scheduled_time": scheduled_time,
            "criticality": criticality
        })
    except Exception as e:
        app.logger.warning(f"Firebase status sync notice: {e}")

    is_critical_miss = (status == "MISSED" and criticality.upper() in ["HIGH", "CRITICAL"])
    if is_critical_miss:
        alert_payload = {
            "type": "CRITICAL_MISSED_DOSE_ALERT",
            "patient_id": patient_id,
            "drug_name": drug_name,
            "scheduled_time": scheduled_time,
            "criticality": criticality,
            "timestamp": record["timestamp"],
            "action_required": f"High risk! Patient missed scheduled dose of {drug_name}."
        }
        broadcast_caregiver_alert(alert_payload)
        notification_service.send_caregiver_push(
            caregiver_id="caregiver_primary",
            patient_name=patient_id,
            drug_name=drug_name,
            criticality=criticality
        )
        try:
            firebase_service.push_caregiver_alert(patient_id, alert_payload)
        except Exception as e:
            app.logger.warning(f"Firebase caregiver alert push notice: {e}")


    return jsonify({
        **event,
        "audit_hash": record["record_hash"],
        "critical_alert_triggered": is_critical_miss
    })


@app.route("/api/patients/<patient_id>/adherence", methods=["GET"])
@require_auth()
def api_patient_adherence(patient_id: str):
    if not can_access_patient(g.current_user, patient_id):
        return forbidden_patient_access(patient_id)
    days = request.args.get("days", 30, type=int)
    summary = get_adherence_summary(patient_id, days=days)
    return jsonify(summary)


# ── OpenFDA Cross-Reference Endpoints ──────────────────────────────────────────

from services.openfda_service import get_fda_adverse_events, get_fda_recalls, get_fda_interactions_label

@app.route("/api/safety/fda/<drug_name>", methods=["GET"])
def api_drug_fda(drug_name: str):
    """Retrieves FDA FAERS adverse event reports, recalls, and package insert warnings."""
    return jsonify({
        "drug_name": drug_name,
        "adverse_events": get_fda_adverse_events(drug_name, limit=6),
        "recalls": get_fda_recalls(drug_name),
        "label_interactions": get_fda_interactions_label(drug_name)
    })


@app.route("/api/safety/fda/crossref", methods=["POST"])
def api_drugs_fda_crossref():
    """Bulk cross-reference multiple medications against OpenFDA databases."""
    data = request.get_json() or {}
    meds = data.get("medications", [])
    report = cross_reference_drugs(meds)
    return jsonify(report)


@app.route("/api/edge/status", methods=["GET"])
def edge_model_status():
    """Returns status and paths of exported edge-ready models."""
    edge_dir = Path(__file__).resolve().parent / "models" / "edge_export"
    files = list(edge_dir.glob("*.pt")) if edge_dir.exists() else []
    return jsonify({
        "edge_ready": len(files) > 0,
        "exported_models": [f.name for f in files],
        "device_target": "CPU / Mobile / WebAssembly",
        "latency_target_ms": "< 150ms"
    })


@app.route("/api/prescriptions/risk-flags", methods=["GET"])
@require_auth()
def api_get_risk_flags():
    """Returns stored medication risk flags for an authorized patient."""
    patient_id = request.args.get("patient_id")
    limit = request.args.get("limit", 10, type=int)
    from services.sqlalchemy_service import get_patient_safety_assessments

    if patient_id:
        if not can_access_patient(g.current_user, patient_id):
            return forbidden_patient_access(patient_id)
        flags = get_patient_safety_assessments(patient_id=patient_id, limit=limit)
    else:
        allowed = allowed_patient_ids(g.current_user)
        if allowed is None:  # ADMIN / CLINICIAN see every patient's flags
            flags = get_patient_safety_assessments(limit=limit)
        else:
            flags = []
            for pid in sorted(allowed):
                flags.extend(get_patient_safety_assessments(patient_id=pid, limit=limit))
            flags.sort(key=lambda f: f.get("created_at") or "", reverse=True)
            flags = flags[:limit]
    return jsonify({"flags": flags, "count": len(flags)})


# =============================================================================
# Medicine Management & QR Code Generation Endpoints
# =============================================================================

@app.route("/api/medicines", methods=["GET"])
@require_auth()
def get_medicines():
    """Get only the medicines belonging to patients the caller may access."""
    from services.sqlalchemy_service import get_session, MedicationSchedule

    requested_patient_id = request.args.get("patient_id")
    if requested_patient_id and not can_access_patient(g.current_user, requested_patient_id):
        return forbidden_patient_access(requested_patient_id)

    allowed = allowed_patient_ids(g.current_user)

    session = get_session()
    try:
        query = session.query(MedicationSchedule).filter(MedicationSchedule.is_active == True)

        if requested_patient_id:
            patient = find_patient(session, requested_patient_id)
            resolved_id = patient.id if patient else requested_patient_id
            query = query.filter(MedicationSchedule.patient_id == resolved_id)
        elif allowed is not None:
            # PATIENT / CAREGIVER: never fall back to the unscoped regimen list.
            if not allowed:
                return jsonify({"medicines": []})
            query = query.filter(MedicationSchedule.patient_id.in_(allowed))

        schedules = query.all()
        medicines = []
        seen = set()
        for s in schedules:
            key = f"{s.brand_name}_{s.dose}"
            if key in seen:
                continue
            seen.add(key)
            sched_times = s.scheduled_times
            if isinstance(sched_times, str):
                try:
                    sched_times = json.loads(sched_times)
                except Exception:
                    sched_times = []
            elif not isinstance(sched_times, list):
                sched_times = []

            medicines.append({
                "id": s.id,
                "name": s.brand_name,
                "generic": s.generic_name,
                "dosage": s.dose,
                "frequency": s.frequency,
                "times": sched_times,
                "criticality": s.criticality.value if hasattr(s.criticality, 'value') else str(s.criticality),
                "meal_timing": s.food_instruction,
                "remaining": s.remaining_pills,
                "warnings": "Narrow therapeutic index - INR monitoring" if "Warfarin" in s.brand_name else None
            })
        return jsonify({"medicines": medicines})
    finally:
        session.close()


@app.route("/api/medicines", methods=["POST"])
@require_auth(allowed_roles=["CLINICIAN", "ADMIN"])
def add_medicine():
    """Add a new medicine (Admin/Clinician only)."""
    from flask import g
    from services.sqlalchemy_service import get_session, Patient, MedicationSchedule, CriticalityLevel
    
    data = request.get_json() or {}
    patient_id = data.get("patient_id")
    
    if not patient_id:
        return jsonify({"error": "patient_id is required"}), 400
    
    session = get_session()
    try:
        patient = session.query(Patient).filter(Patient.id == patient_id).first()
        if not patient:
            return jsonify({"error": "Patient not found"}), 404
        
        criticality = CriticalityLevel(data.get("criticality", "MEDIUM"))
        
        schedule = MedicationSchedule(
            id=_uid(),
            patient_id=patient_id,
            brand_name=data.get("name"),
            generic_name=data.get("generic"),
            dose=data.get("dosage") or data.get("dose") or "1 tab",
            frequency=data.get("frequency", "OD"),
            scheduled_times=json.dumps(data.get("times", ["08:00"])),
            criticality=criticality,
            food_instruction=data.get("meal_timing", "AFTER_FOOD"),
            remaining_pills=data.get("remaining_pills", 30),
            is_active=True
        )
        session.add(schedule)
        session.commit()
        
        return jsonify({
            "message": "Medicine added successfully",
            "medicine_id": schedule.id
        }), 201
    finally:
        session.close()


@app.route("/api/medicines/<medicine_id>", methods=["DELETE"])
@require_auth(allowed_roles=["CLINICIAN", "ADMIN"])
def delete_medicine(medicine_id: str):
    """Delete a medicine (Admin/Clinician only)."""
    from services.sqlalchemy_service import get_session, MedicationSchedule
    
    session = get_session()
    try:
        schedule = session.query(MedicationSchedule).filter(MedicationSchedule.id == medicine_id).first()
        if not schedule:
            return jsonify({"error": "Medicine not found"}), 404
        
        schedule.is_active = False
        session.commit()
        return jsonify({"message": "Medicine deactivated successfully"})
    finally:
        session.close()


@app.route("/api/medicines/generate-qr", methods=["POST"])
@require_auth()
def generate_medicine_qr():
    """Generate QR code for a medicine."""
    import qrcode
    import base64
    from io import BytesIO
    
    data = request.get_json() or {}
    medicine_id = data.get("medicine_id")
    
    if not medicine_id:
        return jsonify({"error": "medicine_id is required"}), 400
    
    from services.sqlalchemy_service import get_session, MedicationSchedule
    session = get_session()
    try:
        schedule = session.query(MedicationSchedule).filter(
            (MedicationSchedule.id == medicine_id) | 
            (MedicationSchedule.brand_name == medicine_id)
        ).first()
        if not schedule:
            return jsonify({"error": "Medicine not found"}), 404

        if not can_access_patient(g.current_user, schedule.patient_id):
            return forbidden_patient_access(schedule.patient_id)

        if isinstance(schedule.scheduled_times, list):
            times = schedule.scheduled_times
        elif isinstance(schedule.scheduled_times, str):
            try:
                times = json.loads(schedule.scheduled_times)
            except Exception:
                times = [schedule.scheduled_times] if schedule.scheduled_times else []
        else:
            times = []

        crit_val = schedule.criticality.value if hasattr(schedule.criticality, 'value') else str(schedule.criticality or "MEDIUM")
        
        qr_data = {
            "v": "1.0",
            "type": "medicine",
            "id": str(schedule.id),
            "name": schedule.brand_name,
            "generic": schedule.generic_name,
            "dosage": schedule.dose,
            "frequency": schedule.frequency,
            "times": times,
            "criticality": crit_val,
            "meal_timing": schedule.food_instruction,
            "remaining": schedule.remaining_pills,
            "child_resistant": getattr(schedule, "child_resistant", True),
            "cap_lock_type": getattr(schedule, "cap_lock_type", "PUSH_AND_TURN"),
            "lock_verified": getattr(schedule, "lock_verified", True),
            "patient_id": schedule.patient_id,
            "created_at": datetime.now().isoformat()
        }
        # Clinically signed bottle payload — verification happens in /api/rx/scan.
        qr_data["signature"] = sign_bottle_qr(qr_data)
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=4,
        )
        qr.add_data(json.dumps(qr_data))
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        
        return jsonify({
            "qr_code": f"data:image/png;base64,{img_str}",
            "qr_data": qr_data
        })
    finally:
        session.close()


# =============================================================================
# Push Notification Endpoints
# =============================================================================

@app.route("/api/notifications/register-device", methods=["POST"])
@require_auth()
def register_push_device():
    """Persist a device token (deduped) for the authenticated user."""
    from services.sqlalchemy_service import (
        get_session, register_device_token,
    )

    data = request.get_json() or {}
    token = data.get("token")
    platform = data.get("platform", "web")  # web, android, ios

    if not token:
        return jsonify({"error": "Device token is required"}), 400

    claims = g.current_user
    role = str(claims.get("role") or "").strip().upper()
    subject = claims.get("sub") or claims.get("id")

    session = get_session()
    try:
        if role == "PATIENT":
            patient = find_patient(session, subject)
            subject_type = "patient"
            subject_id = patient.id if patient else (subject or "patient_mrs_kulkarni_01")
        elif role == "CAREGIVER":
            caregiver = find_caregiver(session, subject)
            subject_type = "caregiver"
            subject_id = caregiver.id if caregiver else subject
        else:
            subject_type = role.lower() or "staff"
            subject_id = subject
    finally:
        session.close()

    try:
        record = register_device_token(
            token=token,
            subject_type=subject_type,
            subject_id=subject_id or "",
            platform=platform,
            user_id=subject,
        )
    except Exception as exc:
        return jsonify({"error": f"Device registration failed: {exc}"}), 400

    return jsonify({
        "message": "Device registered for push notifications",
        "token": token,
        "platform": platform,
        "subject_type": subject_type,
        "subject_id": subject_id,
        "created": record["created"],
    }), 201


@app.route("/api/notifications/send-test", methods=["POST"])
@require_auth()
def send_test_notification():
    """Send a test push notification."""
    from flask import g
    from services.notification_service import NotificationService
    
    notification_service = NotificationService()
    current_user = g.current_user
    
    # Send test notification
    result = notification_service.send_caregiver_push(
        caregiver_id=current_user.get("sub"),
        patient_name="Test Patient",
        drug_name="Test Medication",
        criticality="HIGH"
    )
    
    return jsonify(result)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0").lower() in ("1", "true")
    app.run(host="0.0.0.0", port=port, debug=debug)


