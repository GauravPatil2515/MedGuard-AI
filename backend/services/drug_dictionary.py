"""
MedGuard AI - Indian Brand Name to Generic & Molecular SMILES Dictionary
========================================================================
Maps common Indian commercial formulations to active ingredients, canonical SMILES,
pharmacological classes, and criticality weights for polypharmacy triage.
"""

from typing import Dict, Any, List, Optional

# Clinical ceilings used by multi-ingredient (FDC) duplicate-therapy screening.
MAX_DAILY_PARACETAMOL_MG = 4000
MAX_DAILY_PARACETAMOL_MG_HEPATIC = 2000

PARACETAMOL_SMILES = "CC(=O)Nc1ccc(O)cc1"
IBUPROFEN_SMILES = "CC(C)Cc1ccc(C(C)C(=O)O)cc1"

DRUG_DATABASE: Dict[str, Dict[str, Any]] = {
    # --- Cardiovascular & Anticoagulants ---
    "warfarin": {
        "generic": "Warfarin",
        "smiles": "CC(=O)CC(c1ccccc1)c1c(O)c2ccccc2oc1=O",
        "class": "Anticoagulant (Vitamin K Antagonist)",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Avoid large quantities of leafy green vegetables (high Vitamin K reduces efficacy).", "Avoid cranberry juice."]
    },
    "coumadin": {
        "generic": "Warfarin",
        "smiles": "CC(=O)CC(c1ccccc1)c1c(O)c2ccccc2oc1=O",
        "class": "Anticoagulant (Vitamin K Antagonist)",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Avoid large quantities of leafy green vegetables."]
    },
    "amiodarone": {
        "generic": "Amiodarone",
        "smiles": "CCCCc1oc2ccccc2c1C(=O)c1cc(I)c(OCCN(CC)CC)c(I)c1",
        "class": "Class III Antiarrhythmic",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Avoid grapefruit juice (inhibits CYP3A4 metabolism and elevates toxicity)."]
    },
    "cordarone": {
        "generic": "Amiodarone",
        "smiles": "CCCCc1oc2ccccc2c1C(=O)c1cc(I)c(OCCN(CC)CC)c(I)c1",
        "class": "Class III Antiarrhythmic",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Avoid grapefruit juice."]
    },
    "ecosprin": {
        "generic": "Aspirin",
        "smiles": "CC(=O)Oc1ccccc1C(=O)O",
        "class": "Antiplatelet / Salicylate",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["Take with food to minimize gastric irritation."]
    },
    "aspirin": {
        "generic": "Aspirin",
        "smiles": "CC(=O)Oc1ccccc1C(=O)O",
        "class": "Antiplatelet / Salicylate",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["Take after food."]
    },
    "clopidogrel": {
        "generic": "Clopidogrel",
        "smiles": "COC(=O)[C@H](c1ccccc1Cl)N1CCc2sccc2C1",
        "class": "P2Y12 Antiplatelet",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Avoid omeprazole without doctor consultation."]
    },
    "clopilet": {
        "generic": "Clopidogrel",
        "smiles": "COC(=O)[C@H](c1ccccc1Cl)N1CCc2sccc2C1",
        "class": "P2Y12 Antiplatelet",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Avoid omeprazole."]
    },
    "telma": {
        "generic": "Telmisartan",
        "smiles": "CCCC1=NC2=C(C)C(=C(C=C2N1Cc1ccc(cc1)c1ccccc1C(=O)O)C)C",
        "class": "Angiotensin II Receptor Blocker (ARB)",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["Avoid potassium supplements and salt substitutes containing potassium."]
    },
    "telmisartan": {
        "generic": "Telmisartan",
        "smiles": "CCCC1=NC2=C(C)C(=C(C=C2N1Cc1ccc(cc1)c1ccccc1C(=O)O)C)C",
        "class": "Angiotensin II Receptor Blocker (ARB)",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["Avoid potassium supplements."]
    },
    "telma-h": {
        "generic": "Telmisartan + Hydrochlorothiazide",
        "smiles": "CCCC1=NC2=C(C)C(=C(C=C2N1Cc1ccc(cc1)c1ccccc1C(=O)O)C)C",
        "class": "ARB + Thiazide Diuretic",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["Take in the morning to prevent nighttime urination."],
        "ingredients": [
            {"name": "Telmisartan", "smiles": "CCCC1=NC2=C(C)C(=C(C=C2N1Cc1ccc(cc1)c1ccccc1C(=O)O)C)C", "strength_mg": 40, "class": "Angiotensin II Receptor Blocker (ARB)"},
            {"name": "Hydrochlorothiazide", "smiles": "NS(=O)(=O)c1cc2c(cc1Cl)NC(=O)NC2S(N)(=O)=O", "strength_mg": 12.5, "class": "Thiazide Diuretic"}
        ]
    },
    "met-xl": {
        "generic": "Metoprolol Succinate",
        "smiles": "COCCC1=CC=C(OCC(O)CNC(C)C)C=C1",
        "class": "Beta-1 Adrenergic Blocker",
        "criticality": "HIGH",
        "cns_penetration": True,
        "food_warnings": ["Do not stop taking abruptly; risk of rebound tachycardia."]
    },
    "metoprolol": {
        "generic": "Metoprolol",
        "smiles": "COCCC1=CC=C(OCC(O)CNC(C)C)C=C1",
        "class": "Beta-1 Adrenergic Blocker",
        "criticality": "HIGH",
        "cns_penetration": True,
        "food_warnings": ["Do not stop abruptly."]
    },
    "atorvastatin": {
        "generic": "Atorvastatin",
        "smiles": "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O",
        "class": "HMG-CoA Reductase Inhibitor (Statin)",
        "criticality": "LOW",
        "cns_penetration": False,
        "food_warnings": ["Avoid grapefruit juice (increases statin blood concentration)."]
    },
    "atorva": {
        "generic": "Atorvastatin",
        "smiles": "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O",
        "class": "Statin",
        "criticality": "LOW",
        "cns_penetration": False,
        "food_warnings": ["Avoid grapefruit juice."]
    },

    # --- NSAIDs & Pain Relief ---
    "combiflam": {
        "generic": "Ibuprofen + Paracetamol",
        "smiles": IBUPROFEN_SMILES,
        "class": "NSAID + Analgesic",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["Take with milk or meal to avoid stomach upset.", "Contraindicated with blood thinners."],
        "ingredients": [
            {"name": "Ibuprofen", "smiles": IBUPROFEN_SMILES, "strength_mg": 400, "class": "NSAID"},
            {"name": "Paracetamol", "smiles": PARACETAMOL_SMILES, "strength_mg": 325, "class": "Analgesic / Antipyretic"}
        ],
        "max_daily_paracetamol_mg": MAX_DAILY_PARACETAMOL_MG
    },
    "ibuprofen": {
        "generic": "Ibuprofen",
        "smiles": "CC(C)Cc1ccc(C(C)C(=O)O)cc1",
        "class": "NSAID",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["Take with food."]
    },
    "voveran": {
        "generic": "Diclofenac Sodium",
        "smiles": "O=C(O)Cc1ccccc1Nc1c(Cl)cccc1Cl",
        "class": "NSAID",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["High risk of gastrointestinal bleeding when combined with anticoagulants."]
    },
    "diclofenac": {
        "generic": "Diclofenac",
        "smiles": "O=C(O)Cc1ccccc1Nc1c(Cl)cccc1Cl",
        "class": "NSAID",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["Take after meal."]
    },
    "dolo": {
        "generic": "Paracetamol 650mg",
        "smiles": PARACETAMOL_SMILES,
        "class": "Analgesic / Antipyretic",
        "criticality": "LOW",
        "cns_penetration": True,
        "food_warnings": ["Do not exceed 4g/day to avoid acute hepatotoxicity."],
        "strength_mg": 650,
        "ingredients": [
            {"name": "Paracetamol", "smiles": PARACETAMOL_SMILES, "strength_mg": 650, "class": "Analgesic / Antipyretic"}
        ],
        "max_daily_paracetamol_mg": MAX_DAILY_PARACETAMOL_MG
    },
    # Common OCR / shorthand aliases for Dolo 650 — same record, no duplicated rules.
    "dolo-650": {
        "generic": "Paracetamol 650mg",
        "smiles": PARACETAMOL_SMILES,
        "class": "Analgesic / Antipyretic",
        "criticality": "LOW",
        "cns_penetration": True,
        "food_warnings": ["Do not exceed 4g/day to avoid acute hepatotoxicity."],
        "strength_mg": 650,
        "ingredients": [
            {"name": "Paracetamol", "smiles": PARACETAMOL_SMILES, "strength_mg": 650, "class": "Analgesic / Antipyretic"}
        ],
        "max_daily_paracetamol_mg": MAX_DAILY_PARACETAMOL_MG
    },
    "dolo650": {
        "generic": "Paracetamol 650mg",
        "smiles": PARACETAMOL_SMILES,
        "class": "Analgesic / Antipyretic",
        "criticality": "LOW",
        "cns_penetration": True,
        "food_warnings": ["Do not exceed 4g/day to avoid acute hepatotoxicity."],
        "strength_mg": 650,
        "ingredients": [
            {"name": "Paracetamol", "smiles": PARACETAMOL_SMILES, "strength_mg": 650, "class": "Analgesic / Antipyretic"}
        ],
        "max_daily_paracetamol_mg": MAX_DAILY_PARACETAMOL_MG
    },
    "paracetamol": {
        "generic": "Paracetamol",
        "smiles": PARACETAMOL_SMILES,
        "class": "Analgesic / Antipyretic",
        "criticality": "LOW",
        "cns_penetration": True,
        "food_warnings": ["Limit alcohol consumption."],
        "strength_mg": 500,
        "ingredients": [
            {"name": "Paracetamol", "smiles": PARACETAMOL_SMILES, "strength_mg": 500, "class": "Analgesic / Antipyretic"}
        ],
        "max_daily_paracetamol_mg": MAX_DAILY_PARACETAMOL_MG
    },

    # --- Diabetes & Endocrine ---
    "glycomet": {
        "generic": "Metformin",
        "smiles": "CN(C)C(=N)NC(=N)N",
        "class": "Biguanide Antidiabetic",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Take with meals to reduce gastrointestinal side effects."]
    },
    "metformin": {
        "generic": "Metformin",
        "smiles": "CN(C)C(=N)NC(=N)N",
        "class": "Biguanide Antidiabetic",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Take with food."]
    },
    "amaryl": {
        "generic": "Glimepiride",
        "smiles": "CCc1c(C)c(N(C)C(=O)CCc2ccc(S(=O)(=O)NC(=O)NC3CCC(C)CC3)cc2)on1",
        "class": "Sulfonylurea Antidiabetic",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Take immediately before or with breakfast to prevent hypoglycemia."]
    },

    # --- Gastrointestinal ---
    "pan-d": {
        "generic": "Pantoprazole + Domperidone",
        "smiles": "COc1ccc2[nH]c(S(=O)Cc3ncc(OC)c(OC)c3)nc2c1",
        "class": "PPI + Prokinetic",
        "criticality": "LOW",
        "cns_penetration": False,
        "food_warnings": ["Take 30 minutes before breakfast on an empty stomach."],
        "ingredients": [
            {"name": "Pantoprazole", "smiles": "COc1ccc2[nH]c(S(=O)Cc3ncc(OC)c(OC)c3)nc2c1", "strength_mg": 40, "class": "Proton Pump Inhibitor (PPI)"},
            {"name": "Domperidone", "smiles": "O=C(Nc1ccc(Cl)c2ccccc12)N1CCN(c2ccc(F)cc2)CC1", "strength_mg": 10, "class": "Prokinetic / Antiemetic"}
        ]
    },
    "pantoprazole": {
        "generic": "Pantoprazole",
        "smiles": "COc1ccc2[nH]c(S(=O)Cc3ncc(OC)c(OC)c3)nc2c1",
        "class": "Proton Pump Inhibitor (PPI)",
        "criticality": "LOW",
        "cns_penetration": False,
        "food_warnings": ["Take 30 minutes before breakfast."]
    },

    # --- Antibiotics & Anti-Infectives ---
    "augmentin": {
        "generic": "Amoxicillin + Clavulanic Acid",
        "smiles": "CC1(C)S[C@@H]2[C@H](NC(=O)[C@H](N)c3ccc(O)cc3)C(=O)N2[C@H]1C(=O)O",
        "class": "Penicillin Antibiotic + Beta-lactamase inhibitor",
        "criticality": "MEDIUM",
        "cns_penetration": False,
        "food_warnings": ["Complete the entire prescribed antibiotic course."],
        "ingredients": [
            {"name": "Amoxicillin", "smiles": "CC1(C)S[C@@H]2[C@H](NC(=O)[C@H](N)c3ccc(O)cc3)C(=O)N2[C@H]1C(=O)O", "strength_mg": 625, "class": "Penicillin Antibiotic"},
            {"name": "Clavulanic Acid", "smiles": "CC1(C)OC(=O)C2C1CC(=O)N2O", "strength_mg": 125, "class": "Beta-lactamase Inhibitor"}
        ]
    },
    "ciprofloxacin": {
        "generic": "Ciprofloxacin",
        "smiles": "O=C(O)c1cn(C2CC2)c2cc(N3CCNCC3)c(F)cc2c1=O",
        "class": "Fluoroquinolone Antibiotic",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Do not take with milk, yogurt, or calcium-fortified juice (reduces absorption).", "QT prolongation risk."]
    },
    "azithromycin": {
        "generic": "Azithromycin",
        "smiles": "CC[C@@H]1OC(=O)[C@H](C)[C@@H](O[C@H]2C[C@@](C)(OC)[C@@H](O)[C@H](C)O2)[C@H](C)[C@@H](O[C@@H]3O[C@H](C)C[C@@H](N(C)C)[C@@H]3O)[C@](C)(O)C[C@@H](C)CN(C)[C@H](C)[C@@H](O)[C@]1(C)O",
        "class": "Macrolide Antibiotic",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Can prolong cardiac QT interval, especially when combined with antiarrhythmics."]
    },
    "azithral": {
        "generic": "Azithromycin",
        "smiles": "CC[C@@H]1OC(=O)[C@H](C)[C@@H](O[C@H]2C[C@@](C)(OC)[C@@H](O)[C@H](C)O2)[C@H](C)[C@@H](O[C@@H]3O[C@H](C)C[C@@H](N(C)C)[C@@H]3O)[C@](C)(O)C[C@@H](C)CN(C)[C@H](C)[C@@H](O)[C@]1(C)O",
        "class": "Macrolide Antibiotic",
        "criticality": "HIGH",
        "cns_penetration": False,
        "food_warnings": ["Cardiac QT interval prolongation risk."]
    },

    # --- Geriatric / Beers Criteria flag targets (patient context age >= 65) ---
    "diazepam": {
        "generic": "Diazepam",
        "smiles": "CN1C(=O)CN=C(c2ccccc2)c2cc(Cl)ccc21",
        "class": "Benzodiazepine / Sedative",
        "criticality": "HIGH",
        "cns_penetration": True,
        "food_warnings": ["Avoid alcohol; sedation and fall risk."],
        "beers_criteria": True,
        "beers_note": "Benzodiazepines increase sedation, falls and cognitive impairment in adults >= 65."
    },
    "amitriptyline": {
        "generic": "Amitriptyline",
        "smiles": "CN(C)CCC=C1c2ccccc2CCc2ccccc21",
        "class": "Tricyclic Antidepressant / Anticholinergic",
        "criticality": "HIGH",
        "cns_penetration": True,
        "food_warnings": ["Anticholinergic burden; avoid alcohol."],
        "beers_criteria": True,
        "beers_note": "Strongly anticholinergic TCA; Beers Criteria recommends avoiding in adults >= 65."
    },
    "diphenhydramine": {
        "generic": "Diphenhydramine",
        "smiles": "CN(C)CCOC(c1ccccc1)c1ccccc1",
        "class": "Antihistamine / Anticholinergic",
        "criticality": "MEDIUM",
        "cns_penetration": True,
        "food_warnings": ["Causes drowsiness; avoid alcohol."],
        "beers_criteria": True,
        "beers_note": "Sedating anticholinergic antihistamine; Beers Criteria recommends avoiding in adults >= 65."
    }
}


# Ingredient-name canonicalisation used by fixed-dose-combination (FDC) screening.
_INGREDIENT_ALIASES = {
    "acetaminophen": "paracetamol",
    "paracetamol 650mg": "paracetamol",
    "paracetamol 500mg": "paracetamol",
}


def _ingredient_key(name: str) -> str:
    """Canonical, lowercase ingredient key (acetaminophen == paracetamol)."""
    key = str(name or "").strip().lower()
    key = _INGREDIENT_ALIASES.get(key, key)
    # Strip trailing strength text e.g. "Paracetamol 650mg".
    parts = key.split()
    if len(parts) > 1 and parts[-1].replace(".", "").isdigit():
        key = " ".join(parts[:-1])
    return _INGREDIENT_ALIASES.get(key, key)


def _as_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def get_ingredients(record: Any) -> List[Dict[str, Any]]:
    """
    Return the active ingredient list for a drug record.

    Combination products carry an explicit ``ingredients`` array; single-
    ingredient products are synthesised on the fly so callers can always use
    the same shape. Existing keys/records in DRUG_DATABASE are untouched.
    """
    if isinstance(record, str):
        record = normalize_drug_name(record)
    if not isinstance(record, dict):
        return []

    raw = record.get("ingredients")
    if isinstance(raw, list) and raw:
        result = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            result.append({
                "name": str(item.get("name") or "").strip(),
                "smiles": str(item.get("smiles") or ""),
                "strength_mg": item.get("strength_mg"),
                "class": str(item.get("class") or ""),
            })
        return result

    generic = str(record.get("generic") or record.get("name") or "").strip()
    if not generic:
        return []
    return [{
        "name": generic,
        "smiles": str(record.get("smiles") or ""),
        "strength_mg": record.get("strength_mg"),
        "class": str(record.get("class") or ""),
    }]


def detect_duplicate_therapy(
    normalized_drugs: List[Any],
    paracetamol_ceiling_mg: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Screen a regimen for therapeutic duplication across combination products.

    Accepts normalised records (dicts) or raw drug names. Returns one warning
    per ingredient that appears in two or more distinct products, e.g.
    Combiflam (Ibuprofen + Paracetamol 325 mg) plus Dolo-650 (Paracetamol
    650 mg) -> paracetamol overdose hazard.

    ``paracetamol_ceiling_mg`` can be lowered to 2000 for hepatic impairment.
    """
    ceiling = (
        MAX_DAILY_PARACETAMOL_MG
        if paracetamol_ceiling_mg is None
        else float(paracetamol_ceiling_mg)
    )
    aggregated: Dict[str, Dict[str, Any]] = {}

    for item in normalized_drugs or []:
        record = item if isinstance(item, dict) else normalize_drug_name(str(item))
        if not isinstance(record, dict):
            continue
        product = str(record.get("query_name") or record.get("generic") or item)
        for ingredient in get_ingredients(record):
            key = _ingredient_key(ingredient["name"])
            if not key:
                continue
            bucket = aggregated.setdefault(
                key, {"name": ingredient["name"], "sources": []}
            )
            bucket["sources"].append({
                "product": product,
                "strength_mg": _as_float(ingredient.get("strength_mg")),
                "class": ingredient.get("class", ""),
            })

    warnings: List[Dict[str, Any]] = []
    for key, bucket in aggregated.items():
        sources = bucket["sources"]
        products = sorted({str(s["product"]) for s in sources})
        if len(products) < 2:
            continue
        cumulative_mg = round(sum(_as_float(s["strength_mg"]) for s in sources), 2)
        product_label = " + ".join(products)

        if key == "paracetamol":
            exceeds = cumulative_mg > ceiling
            severity = "CRITICAL" if exceeds else "HIGH"
            message = (
                f"Paracetamol duplication hazard: {product_label} both contain "
                f"paracetamol (cumulative {cumulative_mg:g} mg per dose). "
                f"Concurrent use can exceed the {ceiling:g} mg/day ceiling "
                f"({MAX_DAILY_PARACETAMOL_MG_HEPATIC:g} mg/day in hepatic impairment) "
                "and cause acute hepatotoxicity."
            )
            title = "Duplicate Paracetamol / Fixed-Dose Combination Overlap"
            recommendation = (
                "Avoid combining paracetamol-containing products; use a single "
                "source and track total daily dose."
            )
        else:
            severity = "MODERATE"
            message = (
                f"Duplicate active ingredient '{bucket['name']}' in "
                f"{product_label} (cumulative {cumulative_mg:g} mg per dose)."
            )
            title = f"Duplicate Therapy: {bucket['name']}"
            recommendation = "Review for duplicated active ingredients and deprescribe one product."

        warnings.append({
            "type": "duplicate_therapy",
            "ingredient": bucket["name"],
            "ingredient_key": key,
            "products": products,
            "cumulative_mg": cumulative_mg,
            "ceiling_mg": ceiling if key == "paracetamol" else None,
            "severity": severity,
            "title": title,
            "message": message,
            "action": recommendation,
        })

    return warnings


def normalize_drug_name(raw_name: str) -> Optional[Dict[str, Any]]:
    """
    Fuzzy normalizes user/prescription input to standard drug record.
    Matches Indian brand names, generic names, and dosage strings.
    """
    cleaned = raw_name.lower().strip()
    # Strip dose markers like 500mg, 10mg, etc.
    words = cleaned.replace("-", " ").replace("+", " ").split()
    
    # Direct match first
    if cleaned in DRUG_DATABASE:
        return DRUG_DATABASE[cleaned]
    
    # Check individual tokens
    for token in words:
        for key, record in DRUG_DATABASE.items():
            if token == key or token == record["generic"].lower():
                return record
            if key in token or token in key:
                if len(token) >= 4:
                    return record
                    
    return None
