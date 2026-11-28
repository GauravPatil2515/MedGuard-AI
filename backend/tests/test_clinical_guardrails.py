"""Clinical-correctness guardrails: AD, evidence, FDC, context and FAERS honesty."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
for candidate in (BACKEND_DIR, BACKEND_DIR / "models"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from models.tox_engine import (  # noqa: E402
    AD_OUT_OF_DOMAIN_INTERPRETATION,
    UnifiedToxEngine,
)
from services import openfda_service  # noqa: E402
from services.safety_orchestrator import (  # noqa: E402
    DDI_RULES,
    DDI_SEVERITY_MAPPING,
    SYMBOLIC_DDI_MATRIX,
    MultiDrugSafetyEngine,
)

WARFARIN_SMILES = "CC(=O)CC(c1ccccc1)c1c(O)c2ccccc2oc1=O"
# Structurally bizarre boron cluster: far outside the hERG training chemistry.
BIZARRE_SMILES = "C1B2C3C4B1C5C2C3C45"


class TestApplicabilityDomain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = UnifiedToxEngine(str(BACKEND_DIR / "models"))

    def test_ood_bizarre_smiles_has_no_high_risk_flags(self):
        profile = self.engine.predict(BIZARRE_SMILES, drug_name="Bizarre")

        ad = profile["applicability_domain"]
        for key in ("in_domain", "max_similarity", "reference_size", "action"):
            self.assertIn(key, ad)
        self.assertFalse(ad["in_domain"])
        self.assertLess(ad["max_similarity"], 0.35)
        self.assertLessEqual(ad["reference_size"], 400)
        self.assertEqual(profile["interpretation"], AD_OUT_OF_DOMAIN_INTERPRETATION)
        self.assertIn("laboratory validation", ad["action"])
        # Raw probability is retained for audit even though flags are suppressed.
        self.assertIsNotNone(profile["herg"]["probability"])
        self.assertEqual(profile["high_risk_flags"], [])

    def test_warfarin_is_in_domain_and_keeps_signal(self):
        profile = self.engine.predict(WARFARIN_SMILES, drug_name="Warfarin")

        ad = profile["applicability_domain"]
        self.assertTrue(ad["in_domain"])
        self.assertGreaterEqual(ad["max_similarity"], 0.35)
        self.assertLessEqual(ad["reference_size"], 400)
        self.assertNotEqual(profile["interpretation"], AD_OUT_OF_DOMAIN_INTERPRETATION)
        self.assertAlmostEqual(profile["herg"]["probability"], 0.6719, places=4)
        self.assertTrue(profile["high_risk_flags"])


class TestDDIEvidenceFields(unittest.TestCase):
    EVIDENCE_KEYS = (
        "source", "evidence_level", "dose_dependent",
        "patient_dependent", "needs_citation",
    )

    def test_every_rule_has_honest_evidence_fields(self):
        self.assertTrue(DDI_RULES)
        for key, rule in DDI_RULES.items():
            for field in self.EVIDENCE_KEYS:
                self.assertIn(field, rule, f"{key} missing {field}")
            self.assertIn("MedGuard rulebook v1", rule["source"])
            self.assertEqual(rule["evidence_level"], "guideline_review_required")
            self.assertIs(rule["needs_citation"], True)
            self.assertIsInstance(rule["dose_dependent"], bool)
            self.assertIsInstance(rule["patient_dependent"], bool)

    def test_compat_views_and_interactions_keep_evidence(self):
        pair = tuple(sorted(("warfarin", "combiflam")))
        self.assertIn(pair, DDI_RULES)
        self.assertIn(pair, SYMBOLIC_DDI_MATRIX)
        self.assertIn(pair, DDI_SEVERITY_MAPPING)
        self.assertEqual(SYMBOLIC_DDI_MATRIX[pair]["severity"], "CRITICAL")
        for field in self.EVIDENCE_KEYS:
            self.assertIn(field, DDI_SEVERITY_MAPPING[pair])

        engine = MultiDrugSafetyEngine()
        report = engine.analyze_regimen(["Warfarin", "Combiflam"])
        interactions = report["interactions"]
        self.assertTrue(interactions)
        for interaction in interactions:
            for field in self.EVIDENCE_KEYS:
                self.assertIn(field, interaction)
        self.assertEqual(report["overall_status"], "CRITICAL")
        self.assertAlmostEqual(report["herg_probability"], 0.6719, places=4)
        self.assertIsNotNone(report["conformal_lower"])
        self.assertIsNotNone(report["conformal_upper"])


class TestFdcIngredientScreening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = MultiDrugSafetyEngine()

    def test_combiflam_ingredient_profiles_and_worst_case_aggregation(self):
        report = self.engine.analyze_regimen(["Combiflam"])
        combiflam = next(
            drug for drug in report["drugs"]
            if "ibuprofen" in str(drug.get("generic", "")).lower()
        )

        profiles = combiflam["ingredient_profiles"]
        self.assertEqual(len(profiles), 2)
        names = {entry["name"].lower() for entry in profiles}
        self.assertEqual(names, {"ibuprofen", "paracetamol"})
        for entry in profiles:
            profile = entry["toxicity_profile"]
            self.assertIsInstance(profile, dict)
            self.assertIn("applicability_domain", profile)
            self.assertIn("herg", profile)
            self.assertIsNotNone(entry["cardiotox"]["probability"])

        # Worst ingredient (ibuprofen hERG > paracetamol hERG) sets the product CI.
        ibuprofen = next(e for e in profiles if e["name"].lower() == "ibuprofen")
        self.assertAlmostEqual(
            combiflam["cardiotox"]["probability"],
            ibuprofen["toxicity_profile"]["herg"]["probability"],
            places=4,
        )
        self.assertTrue(combiflam["toxicity_profile"]["ingredient_screening"])


class TestPatientContextExpansion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = MultiDrugSafetyEngine()

    def _alerts(self, drugs, context):
        return self.engine.analyze_regimen(drugs, patient_context=context)["organ_alerts"]

    def test_inr_over_four_critical_warfarin_bleeding_alert(self):
        alerts = self._alerts(["Warfarin"], {"inr": 5.1})
        inr_alerts = [a for a in alerts if a["type"] == "inr_elevated_bleeding_risk"]
        self.assertEqual(len(inr_alerts), 1)
        self.assertEqual(inr_alerts[0]["severity"], "CRITICAL")
        self.assertIn("inr", inr_alerts[0]["source"])
        self.assertEqual(
            self._alerts(["Warfarin"], {"inr": 3.5}), []
        )

    def test_genotype_warfarin_sensitivity_dose_review(self):
        context = {"genotype": {"CYP2C9": "*2/*3", "VKORC1": "-1639 AA"}}
        alerts = self._alerts(["Warfarin"], context)
        pgx = [a for a in alerts if a["type"] == "pharmacogenomic_warfarin_sensitivity"]
        self.assertEqual(len(pgx), 1)
        self.assertEqual(pgx[0]["severity"], "HIGH")
        self.assertIn("CYP2C9", pgx[0]["mechanism"])
        self.assertIn("VKORC1", pgx[0]["mechanism"])

    def test_pregnancy_warfarin_contraindication_and_nsaid_warning(self):
        alerts = self._alerts(["Warfarin", "Combiflam"], {"pregnant": True})
        pregnancy_alerts = [a for a in alerts if a.get("organ") == "pregnancy"]
        self.assertTrue(any(
            a["type"] == "absolute_contraindication"
            and "warfarin" in str(a["drug"]).lower()
            and a["severity"] == "CRITICAL"
            for a in pregnancy_alerts
        ))
        self.assertTrue(any(
            a["type"] == "pregnancy_nsaid_warning"
            and a["severity"] == "HIGH"
            and "third" in a["title"].lower()
            and "trimester" in a["title"].lower()
            for a in pregnancy_alerts
        ))
        report = self.engine.analyze_regimen(
            ["Warfarin"], patient_context={"pregnant": True}
        )
        self.assertEqual(report["overall_status"], "CRITICAL")

    def test_otc_medications_feed_duplicate_and_ddi_screening(self):
        report = self.engine.analyze_regimen(
            ["Warfarin", "Combiflam"],
            patient_context={"otc_medications": ["Ibuprofen"]},
        )
        self.assertTrue(any(
            warning["ingredient_key"] == "ibuprofen"
            for warning in report["duplicate_therapies"]
        ))
        self.assertTrue(any(
            "ibuprofen" in str(interaction["drug_b"]).lower()
            or "ibuprofen" in str(interaction["drug_a"]).lower()
            for interaction in report["interactions"]
        ))
        self.assertEqual(report["context"]["screenings"]["otc_medications_screened"], 1)

    def test_existing_renal_and_hepatic_behaviour_unchanged(self):
        report = self.engine.analyze_regimen(
            ["Metformin", "Ibuprofen"], patient_context={"egfr": 28}
        )
        self.assertEqual(report["overall_status"], "CRITICAL")
        self.assertEqual(
            len([a for a in report["organ_alerts"]
                 if a["type"] == "absolute_contraindication"]),
            2,
        )


class TestOpenFdaHonesty(unittest.TestCase):
    def test_interpretation_and_per_drug_limitation_without_network(self):
        with patch.object(openfda_service, "get_fda_adverse_events", return_value=[]), \
             patch.object(openfda_service, "get_fda_recalls", return_value=[]), \
             patch.object(openfda_service, "get_fda_interactions_label", return_value=[]):
            report = openfda_service.cross_reference_drugs(["Warfarin", "Combiflam"])

        self.assertEqual(
            report["interpretation"],
            "Spontaneous adverse-event reports (FAERS); signals only, "
            "not incidence or causality",
        )
        for name in ("Warfarin", "Combiflam"):
            self.assertIn(name, report["data_limitation"])
            self.assertIn("incidence", report["data_limitation"][name].lower())
            self.assertEqual(
                report["per_drug"][name]["interpretation"], report["interpretation"]
            )
        self.assertEqual(report["openfda_query_count"], 2)
        self.assertFalse(report["has_adverse_events"])


if __name__ == "__main__":
    unittest.main()
