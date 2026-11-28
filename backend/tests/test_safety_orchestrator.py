"""Phase 3 clinical-engine regression tests."""

import json
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
for candidate in (BACKEND_DIR, BACKEND_DIR / "models"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from services.drug_dictionary import (  # noqa: E402
    detect_duplicate_therapy,
    get_ingredients,
    normalize_drug_name,
)
from services.safety_orchestrator import (  # noqa: E402
    DDI_RULES,
    MultiDrugSafetyEngine,
    check_interactions,
)
from models.tox_engine import UnifiedToxEngine  # noqa: E402


class TestSafetyOrchestrator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = MultiDrugSafetyEngine()

    def test_fdc_ingredients_and_paracetamol_duplication(self):
        combiflam = normalize_drug_name("Combiflam")
        ingredients = get_ingredients(combiflam)
        names = {item["name"].lower() for item in ingredients}
        self.assertIn("ibuprofen", names)
        self.assertIn("paracetamol", names)
        self.assertEqual(
            next(i for i in ingredients if i["name"].lower() == "paracetamol")["strength_mg"],
            325,
        )
        for brand in ("telma-h", "pan-d", "augmentin"):
            self.assertGreaterEqual(len(get_ingredients(normalize_drug_name(brand))), 2)

        warnings = detect_duplicate_therapy([
            normalize_drug_name("Combiflam"),
            normalize_drug_name("Dolo-650"),
        ])
        self.assertTrue(warnings)
        self.assertTrue(any(
            w["type"] == "duplicate_therapy"
            and w["ingredient_key"] == "paracetamol"
            and "paracetamol" in w["message"].lower()
            for w in warnings
        ))

    def test_egfr_below_30_absolute_contraindications(self):
        report = self.engine.analyze_regimen(
            ["Metformin", "Ibuprofen"], patient_context={"egfr": 28}
        )
        alerts = report["organ_alerts"]
        contraindications = [
            a for a in alerts if a["type"] == "absolute_contraindication"
        ]
        self.assertEqual(len(contraindications), 2)
        self.assertTrue(all(a["severity"] == "CRITICAL" for a in contraindications))
        self.assertTrue(any("metformin" in (a["drug"] or "").lower()
                            for a in contraindications))
        self.assertTrue(any("ibuprofen" in (a["drug"] or "").lower()
                            for a in contraindications))
        self.assertEqual(report["overall_status"], "CRITICAL")

    def test_calibrated_quantiles_are_loaded_as_direct_margin(self):
        path = BACKEND_DIR / "models" / "calibration_quantiles.json"
        with open(path, "r", encoding="utf-8") as fh:
            expected_q_hat = json.load(fh)["endpoints"]["herg_ic50"]["q_hat"]

        engine = UnifiedToxEngine()
        bounds = engine._conformal_bounds(0.6719, endpoint="herg_ic50")
        for key in ("lower", "upper", "coverage", "q_hat"):
            self.assertIn(key, bounds)
        self.assertEqual(bounds["q_hat_source"], "calibrated_holdout")
        self.assertTrue(bounds["coverage_guaranteed"])
        self.assertAlmostEqual(bounds["q_hat"], expected_q_hat, places=6)
        # q_hat must be used directly as the margin, not halved.
        self.assertAlmostEqual(bounds["upper"] - bounds["lower"], 2 * expected_q_hat,
                               places=6)

    def test_class_level_qt_qt_interaction_detection(self):
        # Azithromycin + ciprofloxacin is NOT an explicit pair in DDI_RULES.
        pair = tuple(sorted(("azithromycin", "ciprofloxacin")))
        self.assertNotIn(pair, DDI_RULES)

        interactions = check_interactions(["Azithromycin", "Ciprofloxacin"])
        self.assertEqual(len(interactions), 1)
        self.assertEqual(interactions[0]["risk_label"], "Major")
        self.assertIn("QT", interactions[0]["description"])

        report = self.engine.analyze_regimen(["Azithromycin", "Ciprofloxacin"])
        self.assertTrue(any(i["detection"] == "class_level"
                            and i["source"] == "class_level_qt_prolongation"
                            for i in report["interactions"]))

    def test_demo_regimen_warfarin_combiflam_preserved(self):
        report = self.engine.analyze_regimen(["Warfarin", "Combiflam"])
        self.assertEqual(report["overall_status"], "CRITICAL")
        self.assertTrue(any(
            i["severity"] == "CRITICAL" and i["source"].startswith("symbolic")
            for i in report["interactions"]
        ))
        self.assertAlmostEqual(report["herg_probability"], 0.6719, places=4)
        self.assertIsNotNone(report["conformal_lower"])
        self.assertIsNotNone(report["conformal_upper"])

    def test_elderly_beers_and_hepatic_ceiling(self):
        report = self.engine.analyze_regimen(
            ["Combiflam", "Dolo-650", "Diazepam"],
            patient_context={"age": 70, "hepatic_impairment": True},
        )
        self.assertEqual(report["context"]["paracetamol_ceiling_mg"], 2000)
        self.assertTrue(any(a["type"] == "beers_criteria"
                            for a in report["organ_alerts"]))
        self.assertTrue(any(a["type"] == "hepatic_ceiling_exceeded"
                            for a in report["organ_alerts"]))


if __name__ == "__main__":
    unittest.main()
