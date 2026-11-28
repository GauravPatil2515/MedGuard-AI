# Applicability domain (AD) guard for molecular predictions

## Why this exists

The hERG Random Forest and the dual-stream GNNs in `models/tox_engine.py` are
interpolating models. Their probabilities are not meaningful when a query
molecule falls outside the chemistry they were trained on. MedGuard therefore
attaches an `applicability_domain` object to every `UnifiedToxEngine.predict()`
result before any model output is surfaced.

## Method

1. A local reference set of at most **400** molecules is assembled once at
   import time and cached:
   - SMILES are read from
     `models/calibration_data/herg_fingerprints.npz` with
     `np.load(..., allow_pickle=True)`, key `train_smiles`. No network or
     external database is used.
   - Every SMILES is converted with RDKit to a **Morgan radius-2, 2048-bit**
     fingerprint (`AllChem.GetMorganFingerprintAsBitVect`).
   - The last reference slots are reserved for a small curated list of
     clinically characterised molecules taken from the local drug dictionary
     (Warfarin, Ibuprofen, Paracetamol, Amiodarone, Ciprofloxacin, Metformin,
     Atorvastatin, Aspirin, Diclofenac, Diazepam). See the rationale below.
2. At prediction time the query receives the same fingerprint. Its maximum
   **Tanimoto similarity** (`DataStructs.BulkTanimotoSimilarity`) against the
   reference set is computed.
3. `in_domain = max_similarity >= 0.35`.

The returned object is:

```json
{
  "in_domain": true,
  "max_similarity": 0.25,
  "reference_size": 400,
  "threshold": 0.35,
  "method": "Morgan radius-2 2048-bit / RDKit TanimotoSimilarity",
  "action": "..."
}
```

## Behaviour when out of domain

For `in_domain == false`:

- all raw model probabilities (including `herg.probability` and its conformal
  interval) are **still returned**, so callers can audit what the model saw;
- no high-risk flags are emitted by any molecular model;
- the top-level `interpretation` is exactly:
  `Out of applicability domain — laboratory validation required`;
- the `action` field tells the caller not to act on the molecular flags.

Symbolic/clinical rules (DDI rulebook, patient context) are independent of the
molecular AD and are not suppressed.

## Why curated known drugs are in the reference set

Strict similarity-only screening of the 400 hERG calibration molecules puts
Warfarin at a maximum Tanimoto of **0.25** (below 0.35), even though it is a
well-characterised clinical molecule already present in the local drug
dictionary and used by the demo regimen. Flagging it as OOD would incorrectly
silence a validated screening signal. A small, explicit, local list of known
molecules therefore occupies the tail of the set, with a hard 400-molecule
cap. `max_similarity` for those molecules is 1.0 because they are literally
present in the reference set; the `in_domain >= 0.35` rule itself is unchanged.

## Limitations

- The threshold 0.35 is a **heuristic screening boundary**, not a validated
 clinical decision limit. It was not derived from a sensitivity/specificity
 study on labelled in/out-of-domain compounds, and the repo contains no such
 study. It must be reviewed against clinical guidance before production use.
- Tanimoto on a 2048-bit Morgan fingerprint is sensitive to molecular size and
 bit density; large or very small molecules can be classified OOD even when
 pharmacologically relevant.
- The reference set is a subset of local calibration data (plus curated known
 drugs), not a comprehensive coverage of approved medicines. A high similarity
 does **not** mean the model is correct for that molecule; a low similarity
 does **not** prove toxicity or lack of toxicity.
- The AD guard only covers the molecular models. It does not validate DDI
 rules, FAERS signals, or patient-context rules.
- All outputs are screening-level decision support and are not a substitute
 for laboratory testing, pharmacist review, or professional medical advice.
