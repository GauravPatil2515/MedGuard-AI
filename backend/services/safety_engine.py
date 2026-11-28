"""
MedGuard AI — Multi-Drug Safety Engine (compatibility shim)
===========================================================

Phase 3 moved the implementation and the single canonical DDI rulebook to
``services.safety_orchestrator``. This module only re-exports the public names
for existing callers (``app.py``, ``copilot_agent.py``, tests). No rules are
defined here — do not add any: edit ``safety_orchestrator.DDI_RULES`` instead.
"""

from services.safety_orchestrator import (  # noqa: F401
    BACKEND_DIR,
    DDI_RULES,
    DDI_SEVERITY_MAPPING,
    MODELS_DIR,
    SYMBOLIC_DDI_MATRIX,
    MultiDrugSafetyEngine,
    check_interactions,
    extract_conditions,
    extract_drugs,
    get_safety_engine,
    load_models,
    lookup_side_effects,
    run_full_pipeline,
    trocr_handwriting_fallback,
)
from services.rx_parser import (  # noqa: F401
    PRESET_PRESCRIPTIONS,
    parse_prescription_text,
)

TOX_ENGINE_AVAILABLE = True
