"""
MedGuard AI — Clinical Safety Orchestrator (Phase 3)
====================================================

Single source of truth for the clinical engine:

  * one canonical, de-duplicated DDI rulebook (``DDI_RULES``) that merges the
    symbolic knowledge-graph matrix with the verified DDI severity mapping;
  * class-level interaction detection (anticoagulant + NSAID, QT + QT) for
    pairs that are not listed explicitly;
  * multi-ingredient fixed-dose-combination (FDC) screening via the drug
    dictionary helpers;
  * patient-organ context (eGFR, age/Beers Criteria, hepatic impairment);
  * Tier-2 molecular toxicity screening + Tier-3 calibrated conformal bounds;
  * shim-compatible text extraction / side-effect functions so that
    ``services.safety_engine`` and ``services.risk_pipeline`` can remain thin
    re-export modules.

No rule tables are duplicated in the shims.
"""

import itertools
import logging
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("medguard.safety_orchestrator")

BACKEND_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BACKEND_DIR / "models"
if str(MODELS_DIR) not in sys.path:
    sys.path.insert(0, str(MODELS_DIR))

from services.drug_dictionary import (
    DRUG_DATABASE,
    MAX_DAILY_PARACETAMOL_MG,
    MAX_DAILY_PARACETAMOL_MG_HEPATIC,
    detect_duplicate_therapy,
    get_ingredients,
    normalize_drug_name,
)

try:
    from models.tox_engine import UnifiedToxEngine
except ImportError:  # pragma: no cover - depends on import context
    try:
        from tox_engine import UnifiedToxEngine
    except ImportError:
        UnifiedToxEngine = None  # type: ignore
        logger.warning("UnifiedToxEngine could not be imported; molecular screening disabled")


# ---------------------------------------------------------------------------
# 1. Canonical DDI rulebook
# ---------------------------------------------------------------------------
# Inputs below are consolidated ONCE at import time into DDI_RULES. They are
# not a second live rulebook: the compat modules re-export derived views of
# DDI_RULES only.

_SYMBOLIC_DDI_INPUTS = [
    (("warfarin", "amiodarone"), "CRITICAL",
     "Severe Anticoagulant Toxicity & QT Prolongation Risk",
     "Amiodarone strongly inhibits CYP2C9 and CYP3A4, causing massive accumulation of Warfarin (INR spike > 5.0) leading to fatal internal hemorrhage, combined with additive hERG cardiac toxicity.",
     "Immediate physician review required. Reduce Warfarin dose by 35-50% and continuously monitor INR and ECG.", 0.95),
    (("warfarin", "combiflam"), "CRITICAL",
     "Severe Gastrointestinal Bleeding & Ulceration Risk",
     "Combiflam (Ibuprofen + Paracetamol) inhibits COX-1 dependent platelet aggregation and causes gastric mucosal injury while Warfarin impairs clotting factor synthesis.",
     "Contraindicated. Discontinue Combiflam. Use topical analgesics or non-NSAID alternatives under clinical supervision.", 0.94),
    (("warfarin", "ibuprofen"), "CRITICAL",
     "Severe Gastrointestinal Bleeding Risk",
     "NSAID inhibition of platelet function synergizes with Warfarin vitamin K antagonism.",
     "Avoid combination. High risk of major bleeding.", 0.92),
    (("warfarin", "diclofenac"), "CRITICAL",
     "Major Hemorrhagic Hazard",
     "Diclofenac displaces Warfarin from plasma albumin and erodes gastrointestinal lining.",
     "Contraindicated. Switch to gastric-safe pain management.", 0.92),
    (("amiodarone", "azithromycin"), "CRITICAL",
     "Fatal Arrhythmia Hazard (Torsades de Pointes / QT Prolongation)",
     "Both agents independently block cardiac hERG (IKr) potassium channels, causing synergistic delayed ventricular repolarization.",
     "Avoid concomitant therapy. Requires continuous telemetry monitoring.", 0.93),
    (("amiodarone", "ciprofloxacin"), "CRITICAL",
     "Additive Cardiac Arrhythmia & QT Prolongation",
     "Synergistic hERG blockade and CYP1A2/CYP3A4 metabolic competition.",
     "Avoid concurrent use. Use alternative antibiotic without QT liability.", 0.91),
    (("amiodarone", "met-xl"), "HIGH",
     "Severe Bradycardia & Atrioventricular (AV) Block",
     "Additive depression of SA node automaticity and AV nodal conduction velocity.",
     "Monitor resting heart rate daily. Adjust beta-blocker titration.", 0.80),
    (("telma", "combiflam"), "HIGH",
     "Acute Kidney Injury & Blunted Antihypertensive Efficacy",
     "NSAIDs inhibit renal prostaglandins while ARBs block angiotensin II, inducing severe glomerular hypoperfusion.",
     "Monitor serum creatinine and blood pressure closely.", 0.82),
    (("telma", "ibuprofen"), "HIGH",
     "Renal Vasoconstriction & Blunted Blood Pressure Control",
     "NSAID prostaglandin inhibition counters Telmisartan vasodilation in afferent renal arterioles.",
     "Avoid chronic NSAIDs with ARBs. Monitor BP and eGFR.", 0.82),
    (("metformin", "alcohol"), "HIGH",
     "Lactic Acidosis Hazard",
     "Ethanol impairs hepatic gluconeogenesis and potentiates Metformin-induced lactate accumulation.",
     "Strictly avoid heavy or binge alcohol intake while on Metformin.", 0.85),
]

# Verified mapping entries not already present in the symbolic matrix.
_VERIFIED_DDI_INPUTS = [
    (("warfarin", "aspirin"), "Major", 0.92,
     "Synergistic antiplatelet and anticoagulant effect increases hemorrhagic danger."),
    (("metformin", "contrast"), "Major", 0.88,
     "Iodinated radiocontrast can precipitate acute renal impairment and lactic acidosis."),
    (("atorvastatin", "clarithromycin"), "Moderate", 0.85,
     "CYP3A4 inhibition elevates statin plasma levels, increasing rhabdomyolysis risk."),
]

_SEVERITY_ORDER = {"SAFE": 0, "LOW": 1, "MODERATE": 2, "HIGH": 3, "CRITICAL": 4}
_RISK_LABEL = {"CRITICAL": "Major", "HIGH": "Moderate",
               "MODERATE": "Moderate", "LOW": "Minor", "SAFE": "None"}


def _pair_key(a: str, b: str) -> Tuple[str, str]:
    """Symmetric canonical key so (a, b) and (b, a) collapse to one rule."""
    return tuple(sorted((str(a).strip().lower(), str(b).strip().lower())))  # type: ignore[return-value]


def _risk_label(severity: str) -> str:
    return _RISK_LABEL.get(str(severity).upper(), "Moderate")


DDI_RULES: Dict[Tuple[str, str], Dict[str, Any]] = {}


def _add_rule(pair, severity: str, title: str, mechanism: str, action: str,
              confidence: float, source: str) -> None:
    key = _pair_key(*pair)
    rule = DDI_RULES.get(key)
    if rule is not None:
        rule["confidence"] = max(float(rule.get("confidence", 0.0)), float(confidence))
        if source not in rule["source"].split("+"):
            rule["source"] = rule["source"] + "+" + source
        return
    DDI_RULES[key] = {
        "drug_a": key[0],
        "drug_b": key[1],
        "severity": severity,
        "title": title,
        "mechanism": mechanism,
        "action": action,
        "confidence": float(confidence),
        "source": source,
    }


for _pair, _sev, _title, _mech, _action, _conf in _SYMBOLIC_DDI_INPUTS:
    _add_rule(_pair, _sev, _title, _mech, _action, _conf, "symbolic_knowledge_graph")

for _pair, _label, _conf, _desc in _VERIFIED_DDI_INPUTS:
    _sev = "CRITICAL" if _label == "Major" else "MODERATE" if _label == "Moderate" else "LOW"
    _add_rule(
        _pair, _sev,
        f"Documented {_label} Interaction: {_pair[0].title()} + {_pair[1].title()}",
        _desc,
        "Review therapy, monitor clinically and consider a safer alternative.",
        _conf, "verified_ddi_mapping",
    )

# The 17 pairs from the historical risk_pipeline.DDI_SEVERITY_MAPPING are now
# derived from DDI_RULES (including both orientations) — no duplicate table.
# Pairs that already existed in the symbolic matrix are merged above.
for _extra, _label, _conf, _desc in [
    (("warfarin", "amiodarone"), "Major", 0.95,
     "High bleeding risk and INR elevation due to CYP2C9 inhibition."),
    (("warfarin", "combiflam"), "Major", 0.94,
     "Severe gastrointestinal bleeding and ulceration risk."),
    (("warfarin", "ibuprofen"), "Major", 0.92,
     "Additive gastrointestinal mucosal ulceration and platelet inhibition."),
    (("amiodarone", "azithromycin"), "Major", 0.93,
     "Synergistic hERG blockade causing QT prolongation and Torsades de Pointes."),
    (("amiodarone", "ciprofloxacin"), "Major", 0.91,
     "Additive QT prolongation and CYP metabolic inhibition."),
    (("telma", "combiflam"), "Moderate", 0.82,
     "NSAID blunts antihypertensive efficacy and impairs renal hemodynamics."),
]:
    _key = _pair_key(*_extra)
    if _key in DDI_RULES:
        # Preserve the richer mechanism from the symbolic rule but keep the
        # verified confidence when it is higher (source is recorded as merged).
        _add_rule(_extra, DDI_RULES[_key]["severity"], DDI_RULES[_key]["title"],
                  DDI_RULES[_key]["mechanism"], DDI_RULES[_key]["action"],
                  _conf, "verified_ddi_mapping")

# Backward-compatible views -------------------------------------------------
SYMBOLIC_DDI_MATRIX: Dict[Tuple[str, str], Dict[str, str]] = {}
DDI_SEVERITY_MAPPING: Dict[Tuple[str, str], Dict[str, Any]] = {}
for (_a, _b), _rule in DDI_RULES.items():
    _sym = {k: _rule[k] for k in ("severity", "title", "mechanism", "action")}
    _map = {
        "risk_label": _risk_label(_rule["severity"]),
        "confidence": _rule["confidence"],
        "description": f"{_rule['title']}: {_rule['mechanism']}",
    }
    SYMBOLIC_DDI_MATRIX[(_a, _b)] = _sym
    SYMBOLIC_DDI_MATRIX[(_b, _a)] = _sym
    DDI_SEVERITY_MAPPING[(_a, _b)] = _map
    DDI_SEVERITY_MAPPING[(_b, _a)] = _map


# ---------------------------------------------------------------------------
# 2. Drug-class detection helpers (class-level interaction rules)
# ---------------------------------------------------------------------------
_ANTICOAGULANT_NAMES = {"warfarin", "coumadin", "acenocoumarol"}
_NSAID_NAMES = {"ibuprofen", "diclofenac", "aspirin", "naproxen",
                "ketorolac", "combiflam", "voveran"}
_QT_NAMES = {"amiodarone", "cordarone", "azithromycin", "azithral",
             "ciprofloxacin", "clarithromycin", "erythromycin",
             "haloperidol", "ondansetron"}
_BEERS_NAMES = {"diazepam", "amitriptyline", "diphenhydramine"}
_METFORMIN_NAMES = {"metformin", "glycomet"}


def _record_names(record: Dict[str, Any], raw_name: Optional[str] = None) -> set:
    values = [record.get("generic"), record.get("query_name"), raw_name]
    for ingredient in get_ingredients(record):
        values.append(ingredient.get("name"))
    names = set()
    for value in values:
        if not value:
            continue
        text = str(value).strip().lower()
        names.add(text)
        for part in re.split(r"[^a-z0-9-]+", text):
            if part:
                names.add(part.strip())
    names.discard("")
    return names


def _class_text(record: Dict[str, Any]) -> str:
    parts = [str(record.get("class") or ""), str(record.get("generic") or "")]
    for ingredient in get_ingredients(record):
        parts.append(str(ingredient.get("class") or ""))
    return " | ".join(parts).lower()


def _is_anticoagulant(record: Dict[str, Any]) -> bool:
    names = _record_names(record)
    return "anticoagulant" in _class_text(record) or bool(names & _ANTICOAGULANT_NAMES)


def _is_nsaid(record: Dict[str, Any]) -> bool:
    names = _record_names(record)
    return "nsaid" in _class_text(record) or bool(names & _NSAID_NAMES)


def _is_qt_prolonging(record: Dict[str, Any]) -> bool:
    names = _record_names(record)
    text = _class_text(record)
    return (
        bool(names & _QT_NAMES)
        or "qt prolong" in text
        or "qt prolongation" in str(record.get("food_warnings", [])).lower()
        or any(term in text for term in (
            "antiarrhythmic", "macrolide antibiotic", "fluoroquinolone"))
    )


def _is_metformin(record: Dict[str, Any]) -> bool:
    return bool(_record_names(record) & _METFORMIN_NAMES) or "biguanide" in _class_text(record)


def _is_warfarin(record: Dict[str, Any]) -> bool:
    return bool(_record_names(record) & _ANTICOAGULANT_NAMES)


def _is_beers_drug(record: Dict[str, Any]) -> bool:
    names = _record_names(record)
    return bool(record.get("beers_criteria")) or bool(names & _BEERS_NAMES) or (
        "beers criteria" in _class_text(record)
    )


def _names_match(names: set, key: str) -> bool:
    for name in names:
        if not name:
            continue
        if name == key:
            return True
        if len(key) >= 4 and key in name:
            return True
        if len(name) >= 4 and name in key:
            return True
    return False


def _find_explicit_rule(names_a: set, names_b: set) -> Optional[Dict[str, Any]]:
    for (a, b), rule in DDI_RULES.items():
        if _names_match(names_a, a) and _names_match(names_b, b):
            return rule
        if _names_match(names_a, b) and _names_match(names_b, a):
            return rule
    return None


def _severity_rank(severity: str) -> int:
    return _SEVERITY_ORDER.get(str(severity).upper(), 0)


def _escalate(severity: str, floor: str) -> str:
    return severity if _severity_rank(severity) >= _severity_rank(floor) else floor


# ---------------------------------------------------------------------------
# 3. Interaction screening (explicit rules + class-level rules + context)
# ---------------------------------------------------------------------------
def _screen_interactions(
    drugs: List[Dict[str, Any]],
    raw_names: List[str],
    patient_context: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Pairwise DDI screen over normalized records."""
    context = patient_context or {}
    try:
        elderly = context.get("age") is not None and float(context["age"]) >= 65
    except (TypeError, ValueError):
        elderly = False

    interactions: List[Dict[str, Any]] = []
    seen_pairs = set()

    for i, j in itertools.combinations(range(len(drugs)), 2):
        rec_a, rec_b = drugs[i], drugs[j]
        names_a = _record_names(rec_a, raw_names[i] if i < len(raw_names) else None)
        names_b = _record_names(rec_b, raw_names[j] if j < len(raw_names) else None)

        rule = _find_explicit_rule(names_a, names_b)
        if rule is not None:
            interaction = {
                "drug_a": rec_a.get("generic") or raw_names[i],
                "drug_b": rec_b.get("generic") or raw_names[j],
                "severity": rule["severity"],
                "risk_label": _risk_label(rule["severity"]),
                "title": rule["title"],
                "mechanism": rule["mechanism"],
                "action": rule["action"],
                "confidence": rule["confidence"],
                "source": rule["source"],
                "detection": "explicit_rule",
            }
        else:
            interaction = None
            # Class-level rule: anticoagulant + NSAID (including FDCs such as
            # Combiflam), even when the exact pair is not in the rulebook.
            if (_is_anticoagulant(rec_a) and _is_nsaid(rec_b)) or (
                    _is_anticoagulant(rec_b) and _is_nsaid(rec_a)):
                interaction = {
                    "drug_a": rec_a.get("generic") or raw_names[i],
                    "drug_b": rec_b.get("generic") or raw_names[j],
                    "severity": "CRITICAL",
                    "risk_label": "Major",
                    "title": "Class-Level Anticoagulant + NSAID Bleeding Hazard",
                    "mechanism": (
                        "An anticoagulant combined with any NSAID (including fixed-dose "
                        "combinations) synergistically impairs haemostasis and injures the "
                        "gastrointestinal mucosa."
                    ),
                    "action": "Avoid the combination; use a non-NSAID analgesic under clinical supervision.",
                    "confidence": 0.93,
                    "source": "class_level_anticoagulant_nsaid",
                    "detection": "class_level",
                }
            # Class-level rule: two QT-prolonging drugs (e.g. azithromycin +
            # ciprofloxacin) not listed as an explicit pair.
            elif _is_qt_prolonging(rec_a) and _is_qt_prolonging(rec_b):
                interaction = {
                    "drug_a": rec_a.get("generic") or raw_names[i],
                    "drug_b": rec_b.get("generic") or raw_names[j],
                    "severity": "CRITICAL",
                    "risk_label": "Major",
                    "title": "Class-Level Additive QT Prolongation / Torsades de Pointes Risk",
                    "mechanism": (
                        "Both agents prolong cardiac repolarisation via hERG/IKr blockade; "
                        "the combination can produce synergistic QT prolongation and "
                        "ventricular arrhythmia."
                    ),
                    "action": "Avoid concomitant therapy; if unavoidable, monitor ECG and electrolytes.",
                    "confidence": 0.90,
                    "source": "class_level_qt_prolongation",
                    "detection": "class_level",
                }

        if interaction is None:
            continue

        # Beers Criteria escalation: elderly patients on Warfarin + NSAID.
        warfarin_nsaid = (
            (_is_warfarin(rec_a) and _is_nsaid(rec_b))
            or (_is_warfarin(rec_b) and _is_nsaid(rec_a))
        )
        if elderly and warfarin_nsaid:
            interaction["severity"] = "CRITICAL"
            interaction["risk_label"] = "Major"
            interaction["title"] += " (Beers Criteria: Elderly GI Bleeding Risk)"
            interaction["action"] += " Patient is >= 65 years: escalate to urgent physician review."
            interaction["confidence"] = max(float(interaction["confidence"]), 0.95)
            interaction["context_escalated"] = True

        pair = _pair_key(str(interaction["drug_a"]), str(interaction["drug_b"]))
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        interactions.append(interaction)

    interactions.sort(
        key=lambda x: (-_severity_rank(x.get("severity", "")), -float(x.get("confidence", 0)))
    )
    return interactions


def _paracetamol_ceiling(patient_context: Optional[Dict[str, Any]]) -> float:
    if patient_context and patient_context.get("hepatic_impairment"):
        return float(MAX_DAILY_PARACETAMOL_MG_HEPATIC)
    return float(MAX_DAILY_PARACETAMOL_MG)


def _build_organ_alerts(
    drugs: List[Dict[str, Any]],
    patient_context: Optional[Dict[str, Any]],
    duplicate_therapies: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Patient-organ context alerts (renal, geriatric, hepatic)."""
    alerts: List[Dict[str, Any]] = []
    context = patient_context or {}

    # --- Renal: eGFR < 30 -> absolute contraindications --------------------
    try:
        egfr = float(context["egfr"]) if context.get("egfr") is not None else None
    except (TypeError, ValueError):
        egfr = None
    if egfr is not None and egfr < 30:
        for rec in drugs:
            contraindication = None
            if _is_metformin(rec):
                contraindication = "Metformin is contraindicated when eGFR < 30 (lactic acidosis)."
            elif _is_nsaid(rec):
                contraindication = "NSAIDs are contraindicated when eGFR < 30 (acute kidney injury)."
            if contraindication:
                alerts.append({
                    "drug": rec.get("generic"),
                    "type": "absolute_contraindication",
                    "organ": "kidney",
                    "severity": "CRITICAL",
                    "title": "Absolute Contraindication: Renal Impairment",
                    "mechanism": f"eGFR {egfr:g} mL/min/1.73m2. " + contraindication,
                    "action": "Do not administer. Escalate to a physician for an alternative regimen.",
                    "source": "patient_context_egfr_lt_30",
                })

    # --- Geriatric: Beers Criteria sedatives / anticholinergics ------------
    try:
        elderly = context.get("age") is not None and float(context["age"]) >= 65
    except (TypeError, ValueError):
        elderly = False
    if elderly:
        for rec in drugs:
            if _is_beers_drug(rec):
                alerts.append({
                    "drug": rec.get("generic"),
                    "type": "beers_criteria",
                    "organ": "cns",
                    "severity": "HIGH",
                    "title": "Beers Criteria: Potentially Inappropriate Medication",
                    "mechanism": str(rec.get("beers_note") or (
                        "Sedative/anticholinergic drug in an adult aged >= 65: "
                        "increased risk of falls, delirium and cognitive decline."
                    )),
                    "action": "Review necessity and consider a safer alternative.",
                    "source": "patient_context_age_gte_65",
                })

    # --- Hepatic: lower paracetamol ceiling + flag exceedance --------------
    ceiling = _paracetamol_ceiling(patient_context)
    if context.get("hepatic_impairment"):
        for warning in duplicate_therapies:
            if warning.get("ingredient_key") == "paracetamol":
                alerts.append({
                    "drug": " + ".join(warning.get("products", [])),
                    "type": "hepatic_ceiling_exceeded",
                    "organ": "liver",
                    "severity": "CRITICAL",
                    "title": "Paracetamol Ceiling Reduced for Hepatic Impairment",
                    "mechanism": warning.get("message", ""),
                    "action": (
                        f"Maximum {ceiling:g} mg/day in hepatic impairment; "
                        "avoid stacked paracetamol-containing products."
                    ),
                    "source": "patient_context_hepatic_impairment",
                })

    return alerts


# ---------------------------------------------------------------------------
# 4. Core safety engine
# ---------------------------------------------------------------------------
class MultiDrugSafetyEngine:
    """
    Production-grade multi-drug safety orchestrator.

    Integrates the canonical symbolic DDI rulebook, class-level pharmacology
    rules, patient-organ context, FDC duplicate-therapy screening, and the
    molecular toxicity suite (hERG RF + Tox21 / ClinTox / BBBP GNNs) with
    calibrated conformal uncertainty bounds.
    """

    FALLBACK_CARDIO = {
        "probability": 0.15,
        "conformal_ci_95": [0.10, 0.20],
        "liability": "LOW",
    }

    def __init__(self):
        self.tox_engine = None
        if UnifiedToxEngine is not None:
            try:
                self.tox_engine = UnifiedToxEngine(str(MODELS_DIR))
                logger.info("MultiDrugSafetyEngine initialized UnifiedToxEngine")
            except Exception as e:
                logger.error(f"Failed to initialize UnifiedToxEngine: {e}")

    # -- public API ---------------------------------------------------------
    def analyze_regimen(
        self,
        drug_names: List[str],
        patient_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Comprehensive multi-drug safety screening. Returns at least:
        overall_status, drug_count, drugs, interactions, food_warnings,
        molecular_warnings, high_risk_missed_dose_candidates,
        duplicate_therapies, organ_alerts, context, plus top-level
        herg_probability / conformal_lower / conformal_upper extracted from
        the highest-risk primary drug (fixes the app.py NULL persistence bug).
        """
        normalized_drugs: List[Dict[str, Any]] = []
        raw_names: List[str] = []

        for name in drug_names or []:
            raw = str(name)
            raw_names.append(raw)
            rec = normalize_drug_name(raw)
            if rec:
                rec_copy = dict(rec)
                rec_copy["query_name"] = raw
                rec_copy["ingredients"] = get_ingredients(rec)
                smiles = rec.get("smiles", "")
                if self.tox_engine and smiles:
                    try:
                        profile = self.tox_engine.predict(smiles, drug_name=rec_copy.get("generic", raw))
                        rec_copy["toxicity_profile"] = profile
                        herg = profile.get("herg") if isinstance(profile, dict) else None
                        if herg:
                            ci = herg.get("confidence_interval", {})
                            rec_copy["cardiotox"] = {
                                "probability": herg.get("probability"),
                                "conformal_ci_95": [ci.get("lower"), ci.get("upper")],
                                "liability": herg.get("risk_level"),
                            }
                        else:
                            rec_copy["cardiotox"] = dict(self.FALLBACK_CARDIO)
                    except Exception as e:
                        logger.error(f"Error profiling {raw}: {e}")
                        rec_copy["cardiotox"] = dict(self.FALLBACK_CARDIO)
                else:
                    rec_copy["cardiotox"] = dict(self.FALLBACK_CARDIO)
            else:
                rec_copy = {
                    "generic": raw.title(),
                    "smiles": "",
                    "class": "General Medication",
                    "criticality": "MEDIUM",
                    "food_warnings": ["Take as directed by physician."],
                    "cardiotox": dict(self.FALLBACK_CARDIO),
                    "query_name": raw,
                }
                rec_copy["ingredients"] = get_ingredients(rec_copy)
            # Guarantee a stable shape for frontend consumers.
            rec_copy.setdefault("toxicity_profile", None)
            rec_copy.setdefault("cardiotox", dict(self.FALLBACK_CARDIO))
            rec_copy.setdefault("ingredients", get_ingredients(rec_copy))
            normalized_drugs.append(rec_copy)

        interactions = _screen_interactions(normalized_drugs, raw_names, patient_context)

        ceiling = _paracetamol_ceiling(patient_context)
        duplicate_therapies = detect_duplicate_therapy(normalized_drugs, ceiling)
        organ_alerts = _build_organ_alerts(
            normalized_drugs, patient_context, duplicate_therapies
        )

        all_food_warnings: List[str] = []
        all_molecular_warnings: List[str] = []
        for drug in normalized_drugs:
            label = drug.get("generic", "Unknown")
            for warning in drug.get("food_warnings", []):
                all_food_warnings.append(f"**{label}**: {warning}")
            profile = drug.get("toxicity_profile")
            if isinstance(profile, dict):
                for flag in profile.get("high_risk_flags", []):
                    all_molecular_warnings.append(f"**{label}**: {flag}")
            for flag in drug.get("context_flags", []):
                all_molecular_warnings.append(f"**{label}**: {flag}")

        overall_status = "SAFE"
        for interaction in interactions:
            if _severity_rank(interaction.get("severity")) > _severity_rank(overall_status):
                overall_status = interaction["severity"]
        for alert in organ_alerts:
            if alert.get("severity") == "CRITICAL":
                overall_status = "CRITICAL"
            elif alert.get("severity") == "HIGH":
                overall_status = _escalate(overall_status, "HIGH")
        for warning in duplicate_therapies:
            overall_status = _escalate(overall_status, warning.get("severity", "HIGH"))

        # Highest-risk primary drug -> top-level hERG + conformal bounds.
        herg_probability = None
        conformal_lower = None
        conformal_upper = None
        best_score = -1.0
        for drug in normalized_drugs:
            profile = drug.get("toxicity_profile")
            herg = profile.get("herg") if isinstance(profile, dict) else None
            if not herg or herg.get("probability") is None:
                continue
            score = float(herg["probability"])
            if score <= best_score:
                continue
            best_score = score
            herg_probability = score
            ci = herg.get("confidence_interval") or {}
            conformal_lower = ci.get("lower")
            conformal_upper = ci.get("upper")
            if conformal_lower is None or conformal_upper is None:
                fallback_ci = drug.get("cardiotox", {}).get("conformal_ci_95", [])
                if len(fallback_ci) == 2:
                    conformal_lower, conformal_upper = fallback_ci

        context: Dict[str, Any] = dict(patient_context or {})
        context["paracetamol_ceiling_mg"] = ceiling
        context["screenings"] = {
            "renal_egfr_lt_30": (context.get("egfr") is not None and
                                str(context.get("egfr")) not in ("", "None") and
                                _safe_float(context.get("egfr")) is not None and
                                _safe_float(context.get("egfr")) < 30),
            "geriatric_beers": (
                _safe_float(context.get("age")) is not None and
                _safe_float(context.get("age")) >= 65
            ),
            "hepatic_paracetamol_ceiling": bool(context.get("hepatic_impairment")),
        }

        return {
            "overall_status": overall_status,
            "drug_count": len(normalized_drugs),
            "drugs": normalized_drugs,
            "interactions": interactions,
            "food_warnings": all_food_warnings,
            "molecular_warnings": all_molecular_warnings,
            "high_risk_missed_dose_candidates": [
                d.get("generic") for d in normalized_drugs
                if d.get("criticality") == "HIGH"
            ],
            "duplicate_therapies": duplicate_therapies,
            "organ_alerts": organ_alerts,
            "context": context,
            "herg_probability": herg_probability,
            "conformal_lower": conformal_lower,
            "conformal_upper": conformal_upper,
        }


def _safe_float(value: Any) -> Optional[float]:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


_ENGINE_SINGLETON: Optional[MultiDrugSafetyEngine] = None


def get_safety_engine() -> MultiDrugSafetyEngine:
    """Lazy singleton used by run_full_pipeline for context-enriched analysis."""
    global _ENGINE_SINGLETON
    if _ENGINE_SINGLETON is None:
        _ENGINE_SINGLETON = MultiDrugSafetyEngine()
    return _ENGINE_SINGLETON


# ---------------------------------------------------------------------------
# 5. Text extraction / side-effect / pipeline compatibility API
# ---------------------------------------------------------------------------
# Lazy-loaded model cache (in-memory singleton)
_MODEL_CACHE: Dict[str, Any] = {
    "pharma_ner": None,
    "disease_ner": None,
    "trocr_processor": None,
    "trocr_model": None,
    "ddi_classifier": None,
    "loaded": False,
}


def load_models() -> Dict[str, Any]:
    """Lazy-load optional NER/OCR/DDI models; fail gracefully when offline."""
    global _MODEL_CACHE
    if _MODEL_CACHE["loaded"]:
        return _MODEL_CACHE

    try:
        from transformers import pipeline
        logger.info("Checking local OpenMed-NER-PharmaDetect pipeline...")
        _MODEL_CACHE["pharma_ner"] = pipeline(
            "ner",
            model="OpenMed/OpenMed-NER-PharmaDetect-SuperMedical-125M",
            aggregation_strategy="simple",
            model_kwargs={"local_files_only": True},
        )
    except Exception:
        logger.info("Using ultra-fast local clinical dictionary for drug extraction.")
        _MODEL_CACHE["pharma_ner"] = None

    try:
        from transformers import pipeline
        _MODEL_CACHE["disease_ner"] = pipeline(
            "ner",
            model="OpenMed/OpenMed-NER-DiseaseDetect-BioMed-335M",
            aggregation_strategy="simple",
            model_kwargs={"local_files_only": True},
        )
    except Exception:
        _MODEL_CACHE["disease_ner"] = None

    try:
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        _MODEL_CACHE["trocr_processor"] = TrOCRProcessor.from_pretrained(
            "microsoft/trocr-base-handwritten", local_files_only=True)
        _MODEL_CACHE["trocr_model"] = VisionEncoderDecoderModel.from_pretrained(
            "microsoft/trocr-base-handwritten", local_files_only=True)
    except Exception:
        _MODEL_CACHE["trocr_processor"] = None
        _MODEL_CACHE["trocr_model"] = None

    try:
        import importlib
        catboost_mod = importlib.import_module("catboost")
        catboost_classifier = getattr(catboost_mod, "CatBoostClassifier")
        model_path = MODELS_DIR / "catboost_model.cbm"
        if model_path.exists():
            clf = catboost_classifier()
            clf.load_model(str(model_path))
            _MODEL_CACHE["ddi_classifier"] = clf
        else:
            _MODEL_CACHE["ddi_classifier"] = None
    except Exception:
        _MODEL_CACHE["ddi_classifier"] = None

    _MODEL_CACHE["loaded"] = True
    return _MODEL_CACHE


def extract_drugs(text: str) -> List[Dict[str, Any]]:
    """Extract drug entities from text (PharmaDetect NER + dictionary fallback)."""
    if not text or not text.strip():
        return []

    try:
        cache = load_models()
        ner_pipe = cache.get("pharma_ner")
        if ner_pipe is not None:
            results = ner_pipe(text)
            merged = []
            for r in results:
                s = r.get("start", None)
                e = r.get("end", None)
                if s is not None and e is not None and e > s:
                    span_text = text[s:e].strip()
                else:
                    span_text = r.get("word", "").replace("##", "").replace("Ġ", "").strip()
                if span_text:
                    if merged and s is not None and (s <= merged[-1]["end"] + 1):
                        merged[-1]["end"] = max(merged[-1]["end"], e)
                        merged[-1]["name"] = text[merged[-1]["start"]:merged[-1]["end"]].strip()
                    else:
                        merged.append({
                            "name": span_text,
                            "start": s if s is not None else 0,
                            "end": e if e is not None else len(span_text),
                            "confidence": round(float(r.get("score", 0.9)), 3),
                        })
            cleaned = [
                m for m in merged
                if m["name"].lower() not in {"tab", "cap", "mg", "mcg", "od", "bd", "tds", "sos"}
                and len(m["name"]) > 2
            ]
            try:
                seen_names = {m["name"].lower() for m in cleaned}
                for brand, info in DRUG_DATABASE.items():
                    for name_variant in [brand, info.get("generic", "")]:
                        if not name_variant or name_variant.lower() in seen_names or len(name_variant) < 3:
                            continue
                        pat = re.compile(r"\b" + re.escape(name_variant) + r"\b", re.IGNORECASE)
                        for match in pat.finditer(text):
                            seen_names.add(name_variant.lower())
                            cleaned.append({
                                "name": name_variant.title(),
                                "start": match.start(),
                                "end": match.end(),
                                "confidence": 0.95,
                            })
            except Exception:
                pass
            if cleaned:
                return cleaned
    except Exception as e:
        logger.warning(f"PharmaDetect NER execution encountered error: {e}")

    try:
        extracted = []
        seen = set()
        for brand, info in DRUG_DATABASE.items():
            for name_variant in [brand, info.get("generic", "")]:
                if not name_variant or name_variant.lower() in seen:
                    continue
                pattern = re.compile(r"\b" + re.escape(name_variant) + r"\b", re.IGNORECASE)
                for m in pattern.finditer(text):
                    seen.add(name_variant.lower())
                    extracted.append({
                        "name": name_variant.title(),
                        "start": m.start(),
                        "end": m.end(),
                        "confidence": 0.88,
                    })
        return extracted
    except Exception as e:
        logger.error(f"Fallback drug extraction failed: {e}")
        return []


def extract_conditions(text: str) -> List[Dict[str, Any]]:
    """Extract condition entities (DiseaseDetect NER + heuristic fallback)."""
    if not text or not text.strip():
        return []

    try:
        cache = load_models()
        disease_pipe = cache.get("disease_ner")
        if disease_pipe is not None:
            results = disease_pipe(text)
            extracted = []
            for r in results:
                entity_name = r.get("word", "").strip()
                if entity_name:
                    extracted.append({
                        "name": entity_name,
                        "start": r.get("start", 0),
                        "end": r.get("end", 0),
                        "confidence": round(float(r.get("score", 0.9)), 3),
                    })
            if extracted:
                return extracted
    except Exception as e:
        logger.warning(f"DiseaseDetect NER execution encountered error: {e}")

    common_conditions = [
        "hypertension", "diabetes", "type 2 diabetes", "atrial fibrillation",
        "arrhythmia", "post-cabg", "myocardial infarction", "angina",
        "asthma", "copd", "heart failure", "dyslipidemia", "hyperlipidemia",
        "gastritis", "osteoarthritis", "chronic kidney disease",
    ]
    extracted = []
    seen = set()
    for cond in common_conditions:
        pattern = re.compile(r"\b" + re.escape(cond) + r"\b", re.IGNORECASE)
        for m in pattern.finditer(text):
            if cond.lower() not in seen:
                seen.add(cond.lower())
                extracted.append({
                    "name": cond.title(),
                    "start": m.start(),
                    "end": m.end(),
                    "confidence": 0.85,
                })
    return extracted


def check_interactions(
    drug_list: List[str],
    threshold: float = 0.6,
    patient_context: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Pairwise DDI evaluation over the canonical rulebook, including
    class-level anticoagulant+NSAID and QT+QT detection.
    """
    if not drug_list or len(drug_list) < 2:
        return []

    cleaned_drugs: List[str] = []
    seen = set()
    for entry in drug_list:
        if isinstance(entry, dict):
            name = entry.get("name") or entry.get("identified_name") or entry.get("generic", "")
        else:
            name = str(entry)
        name_clean = str(name).strip()
        if name_clean and name_clean.lower() not in seen:
            seen.add(name_clean.lower())
            cleaned_drugs.append(name_clean)

    if len(cleaned_drugs) < 2:
        return []

    records: List[Dict[str, Any]] = []
    for name in cleaned_drugs:
        record = normalize_drug_name(name)
        if not record:
            record = {
                "generic": name.title(),
                "smiles": "",
                "class": "General Medication",
                "criticality": "MEDIUM",
                "food_warnings": [],
            }
        copy = dict(record)
        copy["query_name"] = name
        copy["ingredients"] = get_ingredients(record)
        records.append(copy)

    screened = _screen_interactions(records, cleaned_drugs, patient_context)
    results = []
    for interaction in screened:
        confidence = float(interaction.get("confidence", 0.0))
        risk_label = interaction.get("risk_label", "None")
        if confidence < threshold or risk_label not in ("Major", "Moderate", "Minor"):
            continue
        results.append({
            "drug_a": interaction["drug_a"],
            "drug_b": interaction["drug_b"],
            "risk_label": risk_label,
            "confidence": round(confidence, 2),
            "description": f"{interaction.get('title', '')}: {interaction.get('mechanism', '')}",
        })
    return results


def lookup_side_effects(drug_name: str) -> Dict[str, Any]:
    """OpenFDA adverse-event cross-reference with graceful offline fallback."""
    if not drug_name or not drug_name.strip():
        return {"drug": drug_name, "reactions": []}

    try:
        from services.openfda_service import get_fda_adverse_events
        adverse_events = get_fda_adverse_events(drug_name, limit=6)
        if adverse_events:
            return {
                "drug": drug_name,
                "reactions": [e["reaction"] for e in adverse_events],
                "details": adverse_events,
            }
    except Exception as e:
        logger.warning(f"OpenFDA lookup failed for {drug_name}: {e}")

    try:
        import requests
        url = "https://api.fda.gov/drug/event.json"
        params = {
            "search": f'patient.drug.medicinalproduct:"{drug_name}"',
            "count": "patient.reaction.reactionmeddrapt.exact",
            "limit": 5,
        }
        resp = requests.get(url, params=params, timeout=4)
        if resp.status_code == 200:
            data = resp.json()
            reactions = [r.get("term", "").title() for r in data.get("results", [])]
            return {
                "drug": drug_name,
                "reactions": reactions,
                "details": [
                    {"reaction": r.get("term", "").title(), "count": r.get("count", 0)}
                    for r in data.get("results", [])
                ],
            }
    except Exception as e:
        logger.warning(f"Direct OpenFDA fallback request failed for {drug_name}: {e}")

    return {"drug": drug_name, "reactions": [], "details": []}


def trocr_handwriting_fallback(image_bytes: bytes) -> Optional[str]:
    """Offline TrOCR handwriting fallback when primary OCR is degraded."""
    try:
        cache = load_models()
        processor = cache.get("trocr_processor")
        model = cache.get("trocr_model")
        if processor is None or model is None:
            return None
        import io
        from PIL import Image
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        pixel_values = processor(image, return_tensors="pt").pixel_values
        generated_ids = model.generate(pixel_values)
        return processor.batch_decode(generated_ids, skip_special_tokens=True)[0].strip()
    except Exception as e:
        logger.warning(f"TrOCR handwriting fallback failed: {e}")
        return None


def run_full_pipeline(
    ocr_text: str,
    patient_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Orchestrate risk analysis: drug/condition extraction, canonical DDI screen,
    OpenFDA side effects. When ``patient_context`` is supplied, also returns
    duplicate_therapies, organ_alerts and the patient context assessment.
    """
    drugs = extract_drugs(ocr_text)
    conditions = extract_conditions(ocr_text)
    drug_names = [d["name"] for d in drugs]
    interactions = check_interactions(drug_names, threshold=0.6,
                                      patient_context=patient_context)

    side_effects = []
    for drug_name in drug_names:
        se = lookup_side_effects(drug_name)
        if se.get("reactions"):
            side_effects.append(se)

    needs_review = any(
        i.get("risk_label") in ("Major", "Moderate") for i in interactions
    )
    result: Dict[str, Any] = {
        "drugs": drugs,
        "conditions": conditions,
        "interactions": interactions,
        "side_effects": side_effects,
        "needs_review": needs_review,
        "disclaimer": "AI-generated, not a substitute for professional medical advice.",
    }

    if patient_context is not None:
        try:
            safety_report = get_safety_engine().analyze_regimen(
                drug_names, patient_context=patient_context
            )
            result["duplicate_therapies"] = safety_report["duplicate_therapies"]
            result["organ_alerts"] = safety_report["organ_alerts"]
            result["context"] = safety_report["context"]
            result["herg_probability"] = safety_report.get("herg_probability")
            result["conformal_lower"] = safety_report.get("conformal_lower")
            result["conformal_upper"] = safety_report.get("conformal_upper")
        except Exception as e:
            logger.error(f"Context-enriched pipeline analysis failed: {e}")
            result["duplicate_therapies"] = []
            result["organ_alerts"] = []
            result["context"] = dict(patient_context)

    return result
