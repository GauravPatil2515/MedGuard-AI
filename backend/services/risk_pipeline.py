"""
MedGuard AI — Self-Hosted Clinical Risk Analysis Pipeline (compatibility shim)
==============================================================================

Phase 3 consolidated all extraction, DDI screening and pipeline orchestration
into ``services.safety_orchestrator``. This module is a thin re-export layer:
it contains no rule tables of its own. ``DDI_SEVERITY_MAPPING`` is a derived
view of the canonical ``DDI_RULES`` in the orchestrator.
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
