#!/usr/bin/env python3
"""
Upload Comprehensive Drug Toxicity Guide and update README on Hugging Face
"""

import os
import sys

from huggingface_hub import HfApi

# Credentials must come from the environment — never commit a write token.
TOKEN = os.environ.get("HF_TOKEN")
REPO_ID = os.environ.get("HF_REPO_ID", "GauravPatil2515/medguard-admet-neurosymbolic")

if not TOKEN:
    print("Set HF_TOKEN to a Hugging Face write token before running this script.")
    sys.exit(1)

api = HfApi(token=TOKEN)

treatise_content = """# Comprehensive Guide to Drug Toxicity, Molecular Mechanisms, and In Silico Safety Screening

---

## 1. Fundamentals of Drug Toxicity: From Molecular Pharmacology to Clinical Pathology

Drug toxicity refers to the spectrum of adverse structural, functional, or biochemical alterations induced in biological systems by xenobiotics (pharmaceutical compounds). In pharmacology and drug development, toxicity is governed by the classical Paracelsian paradigm: *"Sola dosis facit venenum"* (the dose alone makes the poison). Modern molecular pharmacology expands this principle into two interrelated domains:

$$\\text{Toxicity Risk} = f(\\text{Toxicokinetics}, \\text{Toxicodynamics}, \\text{Polypharmacy Context}, \\text{Genetic Polymorphism})$$

### 1.1 Toxicokinetics vs. Toxicodynamics
* **Toxicokinetics (TK)**: Describes the time-course of xenobiotic absorption, distribution, metabolism, and excretion (ADME) at elevated or repetitive doses. Non-linear kinetics frequently arise when metabolic pathways (e.g., hepatic Cytochrome P450 enzymes) or plasma-protein binding sites (e.g., serum albumin) saturate, causing exponential surges in free (unbound) plasma concentration ($C_{\\text{free}}$).
* **Toxicodynamics (TD)**: Describes the biochemical and molecular interactions of the compound (or its reactive metabolites) with biological targets—including receptors, ion channels, enzymes, and intracellular organelles—that initiate pathological cascades.

### 1.2 On-Target vs. Off-Target Toxicity
* **On-Target Toxicity (Exaggerated Pharmacology)**: Adverse outcomes mediated through the intended therapeutic receptor. For instance, excessive inhibition of the target enzyme by the anticoagulant Warfarin (inhibition of Vitamin K Epoxide Reductase, VKORC1) leads directly to hypoprothrombinemia and life-threatening internal hemorrhage.
* **Off-Target Toxicity**: Unintended engagement with secondary biological macromolecules structurally unrelated to the primary indication. The most notorious clinical example is the high-affinity blockade of cardiac $K_v11.1$ (hERG) channels by non-cardiovascular drugs (such as the antihistamine Terfenadine or the gastroprokinetic Cisapride), causing lethal cardiac dysrhythmias.

### 1.3 Therapeutic Index & Margin of Safety
The narrowness of the therapeutic window dictates clinical fatality risk. The **Therapeutic Index (TI)** is traditionally quantified as:

$$\\text{TI} = \\frac{\\text{TD}_{50}}{\\text{ED}_{50}} \\quad \\text{or} \\quad \\text{Margin of Safety (MOS)} = \\frac{\\text{TD}_{01}}{\\text{ED}_{99}}$$

Where $\\text{TD}_{50}$ is the median toxic dose and $\\text{ED}_{50}$ is the median effective therapeutic dose. Drugs with narrow therapeutic indices (NTIs)—such as Warfarin ($\\text{TI} < 2$), Digoxin, Lithium, and Theophylline—require strict computational surveillance because minute perturbations in clearance or drug-drug competition trigger severe toxicity.

---

## 2. Organ-Specific Toxicities & Critical Molecular Pathways

### 2.1 Cardiac Toxicity: The hERG Potassium Channel & Torsades de Pointes
The human ether-à-go-go-related gene (*KCNH2*, encoding the $K_v11.1$ voltage-gated potassium channel) carries the rapid delayed rectifier current ($I_{\\text{Kr}}$) responsible for Phase 3 repolarization of the cardiac ventricular action potential.

#### Pathophysiological Sequence:
1. **Pore Cavity Trapping**: Due to a uniquely wide inner vestibule and two aromatic residues (Tyr652 and Phe656), the hERG channel promiscuously traps lipophilic, basic, aromatic drug molecules across diverse therapeutic classes.
2. **Delayed Repolarization**: Blockade of $I_{\\text{Kr}}$ lengthens ventricular action potential duration (APD), reflected on the surface 12-lead ECG as **QTc Interval Prolongation** ($\\text{QTc} > 500\\text{ ms}$ or $\\Delta\\text{QTc} > 60\\text{ ms}$).
3. **Early Afterdepolarizations (EADs)**: Prolonged repolarization allows L-type $\\text{Ca}^{2+}$ channels to recover from inactivation and reopen, firing aberrant secondary depolarizations during the vulnerable window.
4. **Torsades de Pointes (TdP)**: EADs trigger polymorphic ventricular tachycardia characterized by sinusoidal twisting of QRS complexes around the isoelectric line, rapidly degenerating into ventricular fibrillation and sudden cardiac death (SCD).

Regulatory mandates under **ICH S7B** and **ICH E14** require pre-clinical in vitro hERG patch-clamp assays and clinical thorough QT (TQT) studies for prospective drug entities prior to regulatory approval.

### 2.2 Hepatotoxicity & Drug-Induced Liver Injury (DILI)
The liver is the principal metabolic clearinghouse for lipophilic drugs. Consequently, it is the primary site of toxic metabolite generation.

* **Intrinsic DILI (Predictable & Dose-Dependent)**: Classic example: **Acetaminophen (Paracetamol)**. Under therapeutic dosing, 90% is conjugated via glucuronidation and sulfation. Under high doses or CYP2E1 induction, excess compound shunts to Cytochrome P450, forming the reactive electrophile **$N$-acetyl-$p$-benzoquinone imine (NAPQI)**. Once hepatic **glutathione (GSH)** stores are depleted ($<30\\%$ baseline), NAPQI covalently binds to mitochondrial protein thiols, inducing mitochondrial permeability transition pore (MPTP) opening, ATP depletion, and acute centrilobular hepatocellular necrosis.
* **Idiosyncratic DILI (Unpredictable & Immune-Mediated)**: Driven by human leukocyte antigen (HLA) allele variants and reactive metabolites that act as haptens, presenting neo-antigens to T-cells and sparking autoimmune hepatitis.

### 2.3 Neurotoxicity & Blood-Brain Barrier Permeability (BBBP)
The Blood-Brain Barrier (BBB) consists of capillary endothelial cells with tight junctions (claudin-5, occludin), supported by astrocyte end-feet and pericytes.
* **CNS Permeation Mechanics**: Non-ionized, lipophilic molecules with low polar surface area ($\\text{TPSA} < 90\\text{ \\AA}^2$) and low molecular weight ($\\text{MW} < 450\\text{ Da}$) freely traverse the BBB via passive transcellular diffusion.
* **Geriatric Vulnerability**: In elderly patients, baseline endothelial tight-junction integrity degrades. Central penetration of drugs with anticholinergic or dopaminergic properties (e.g., sedatives, first-generation antihistamines, tricyclic antidepressants) induces acute confusion, delirium, impaired motor coordination, and permanent cognitive acceleration.

---

## 3. Polypharmacy & Drug-Drug Interactions (DDIs)

Polypharmacy—the concurrent daily ingestion of $\\ge 5$ distinct medications—alters individual drug safety profiles through pharmacokinetic (PK) and pharmacodynamic (PD) crosstalk.

### 3.1 Cytochrome P450 (CYP) Competitive Inhibition
The Phase I hepatic heme-thiolate monooxygenase superfamily handles over 75% of clinical drug clearance:

$$\\text{RH} + \\text{O}_2 + \\text{NADPH} + \\text{H}^+ \\xrightarrow{\\text{CYP450}} \\text{ROH} + \\text{H}_2\\text{O} + \\text{NADP}^+$$

| Isoenzyme | Key Substrates | Potent Inhibitors (Toxicity Triggers) | Potent Inducers (Failure Triggers) |
| :--- | :--- | :--- | :--- |
| **CYP3A4 / 5** (~50% of drugs) | Atorvastatin, Amlodipine, Amiodarone, Cyclosporine | Ketoconazole, Clarithromycin, Grapefruit juice (furanocoumarins) | Rifampin, St. John’s Wort, Carbamazepine |
| **CYP2C9** | $S$-Warfarin, Phenytoin, Glipizide, Celecoxib | Amiodarone, Fluconazole, Metronidazole | Rifampin, Secobarbital |
| **CYP2D6** | Metoprolol, Codeine, Tramadol, Fluoxetine | Quinidine, Paroxetine, Fluoxetine | Non-inducible (genetically polymorphic) |

$$\\text{AUC}_{\\text{inhibited}} = \\text{AUC}_{\\text{control}} \\times \\left( 1 + \\frac{[I]}{K_i} \\right)$$

### 3.2 Pharmacodynamic Synergism: The Warfarin–NSAID Hazard
* **Warfarin**: Antagonizes VKORC1, blocking gamma-carboxylation of clotting factors II, VII, IX, and X.
* **NSAIDs (e.g., Ibuprofen, Diclofenac, Combiflam)**: Inhibit COX-1, shutting down gastric mucosal $\\text{PGE}_2$ and platelet $\\text{TXA}_2$.
* **The Clinical Collision**: Impaired primary hemostasis (platelet unresponsiveness) combined with impaired secondary hemostasis (depleted clotting factor cascades) on top of gastric mucosal erosions escalates major upper gastrointestinal bleeding risk by **300% to 500%**.

---

## 4. Tox21 Cellular Stress & Endocrine Disruption Profiling

The US Federal Tox21 Initiative (NIH/NCATS, EPA, and FDA) established an automated quantitative screening panel tracking **12 target toxicity endpoints**:

1. **Nuclear Receptor Pathways (Endocrine Disruption)**: NR-ER, NR-AR, NR-AhR, NR-Aromatase, NR-PPAR-gamma, NR-ER-LBD, NR-AR-LBD.
2. **Cellular Stress Pathways (Intrinsic Cytotoxicity)**:
   * **SR-MMP**: Loss of mitochondrial inner-membrane electrochemical potential ($\\Delta\\Psi_m$).
   * **SR-ARE**: Upregulation of the Keap1-Nrf2 antioxidant pathway indicating severe oxidative stress.
   * **SR-ATAD5**: Biomarker for replication fork stall and direct genomic DNA damage.
   * **SR-HSE**: Heat shock element stress response.
   * **SR-p53**: Activation of the p53 tumor suppressor checkpoint.

---

## 5. Geometric Deep Learning for Predictive Toxicology

MedGuard AI deploys **Geometric Deep Learning** over molecular graphs:

### 5.1 Dual-Stream GSATGINE Architecture
* **Stream A (Local Graph Stream)**: GSATGINE with stochastic edge-attention and an Information Bottleneck (IB) objective to identify the exact toxicophore causally responsible for toxicity:
  $$\\mathcal{L}_{\\text{IB}} = \\mathcal{L}_{\\text{task}}(Y, \\hat{Y}) + \\beta \\cdot I(G; G_{\\text{sub}})$$
* **Stream B (Global Physicochemical Stream)**: Dense property vectors (TPSA, MolWt, LogP, HBD/HBA, 2048-bit ECFP4 Morgan fingerprints).
* **Gated Multi-Scale Fusion Head**: Smoothly interpolates between local toxicophores and diffuse binding envelopes:
  $$\\mathbf{h}_{\\text{fused}} = \\sigma(\\text{MLP}([\\mathbf{h}_{\\text{local}} \\parallel \\mathbf{h}_{\\text{global}}]))$$

---

## 6. Uncertainty Quantification: Conformal Prediction

Standard deep learning produces overconfident point estimates. MedGuard AI applies **Mondrian Split-Conformal Prediction**, generating calibrated prediction sets with guaranteed finite-sample coverage:

$$\\mathbb{P}\\left( Y_{\\text{test}} \\in C(X_{\\text{test}}) \\right) \\ge 1 - \\alpha$$

Where $\\alpha = 0.05$ guarantees $\\ge 95\\%$ empirical coverage. If the conformal set outputs $C(X) = \\{\\text{Safe}, \\text{Toxic}\\}$, the model flags **high epistemic uncertainty**, requiring mandatory clinician review.

---

## 7. The Neuro-Symbolic Paradigm in Clinical Safety

MedGuard AI combines deterministic clinical rules with deep geometric neural models:
1. **Symbolic Knowledge Base**: Instantly flags deterministic, clinical-grade pair contradictions (e.g., Warfarin + Amiodarone) with microsecond latency and zero hallucinations.
2. **Geometric GNN Suite**: Evaluates the molecular bond topology of novel or unlisted compounds across hERG, Tox21, ClinTox, and BBBP.
3. **Conformal Uncertainty Guard**: Mathematically guarantees bounded confidence intervals.
4. **21 CFR Part 11 Audit Trail**: Logs every safety evaluation to a cryptographically verifiable SHA-256 hash-chained ledger.
"""

print("Uploading DRUG_TOXICITY_GUIDE.md...")
api.upload_file(
    path_or_fileobj=treatise_content.encode("utf-8"),
    path_in_repo="DRUG_TOXICITY_GUIDE.md",
    repo_id=REPO_ID,
    repo_type="model",
)
print("✅ Uploaded DRUG_TOXICITY_GUIDE.md")

full_readme = f"""---
language:
- en
license: mit
library_name: pytorch
tags:
- chemistry
- molecular-property-prediction
- graph-neural-network
- adme
- toxicology
- cardiotoxicity
- herg
- tox21
- clintox
- neuro-symbolic
datasets:
- chembl
- tdc
metrics:
- roc_auc
- accuracy
---

# MedGuard-AI: Neuro-Symbolic ADMET & Cardiotoxicity Models

This repository provides pre-trained molecular deep learning and machine learning models developed for **MedGuard-AI / SAFE CAP⁺**, an open-source clinical medication safety platform.

The suite evaluates chemical structures directly from SMILES strings for:
1. **Cardiac $I_{{Kr}}$ hERG Channel Blockade** (Drug-induced QT-prolongation risk).
2. **Multi-Pathway Cellular & Endocrine Stress** (Tox21 12-endpoint panel).
3. **FDA Clinical Trial Toxicity Failures** (ClinTox benchmark).
4. **Blood-Brain Barrier Permeation** (BBBP CNS penetration).
5. **Hepatic Metabolic Clearance** ($mL/\\min/\\text{{kg}}$).

---

## 📊 Model Architectures & Benchmarks

| Endpoint | Architecture | Features | Benchmark / Dataset | Performance |
| :--- | :--- | :--- | :--- | :--- |
| **hERG Cardiotoxicity** | Random Forest ($n=300$) | 2048-bit ECFP4 (radius=2) | ChEMBL / TDC ($IC_{{50}} \\le 10\\,\\mu\\text{{M}}$) | **ROC-AUC: 0.8627**, Acc: 79.5% |
| **Tox21 (12 Pathways)** | Dual-Stream GSATGINE | Molecular Graph + Morgan Fingerprints | NIH/NCATS Tox21 Challenge | Multi-task BCE |
| **ClinTox Failure** | Dual-Stream GSATGINE | Molecular Graph + Morgan Fingerprints | MoleculeNet ClinTox | Dual-task (FDA/Tox) |
| **Blood-Brain Barrier** | 5-layer Attention GIN | Molecular Graph | MoleculeNet BBBP | Binary Classification |
| **Metabolic Clearance** | 5-layer Attention GIN | Molecular Graph | TDC Clearance | Continuous Regression |

---

## 💻 Quickstart: Running Inference

### 1. Download Model Files from Hub
```python
from huggingface_hub import hf_hub_download
import joblib
from rdkit import Chem
from rdkit.Chem import AllChem
import numpy as np

# Download the hERG model
herg_model_path = hf_hub_download(
    repo_id="{REPO_ID}",
    filename="herg_rf_model.pkl"
)
herg_model = joblib.load(herg_model_path)

def predict_herg(smiles: str) -> float:
    mol = Chem.MolFromSmiles(smiles)
    fp = AllChem.GetMorganFingerprintAsBitVect(mol, radius=2, nBits=2048)
    arr = np.zeros((1, 2048), dtype=np.float32)
    for idx in fp.GetOnBits():
        arr[0, idx] = 1.0
    prob = herg_model.predict_proba(arr)[0][1]
    return float(prob)

# Example: Amiodarone (known high-risk cardiotoxic drug)
prob = predict_herg("CCCCc1oc2ccccc2c1C(=O)c1cc(I)c(OCCN(CC)CC)c(I)c1")
print(f"hERG Cardiotoxicity Probability: {{prob:.4f}}")
```

### 2. Loading the Dual-Stream GSATGINE PyTorch Model
```python
import torch
from huggingface_hub import hf_hub_download

ckpt_path = hf_hub_download(
    repo_id="{REPO_ID}",
    filename="dual_stream_clintox_s42.pt"
)

state_dict = torch.load(ckpt_path, map_location="cpu", weights_only=False)
print("✅ ClinTox Dual-Stream GSAT model loaded successfully.")
```

---

{treatise_content}

---

## 📜 Citation & References

```bibtex
@misc{{patil2026medguard,
  title={{MedGuard AI: A Neuro-Symbolic Clinical Medication Safety Platform}},
  author={{Patil, Gaurav}},
  year={{2026}},
  publisher={{Hugging Face}},
  howpublished={{\\url{{https://huggingface.co/{REPO_ID}}}}}
}}
```
"""

print("Updating README.md...")
api.upload_file(
    path_or_fileobj=full_readme.encode("utf-8"),
    path_in_repo="README.md",
    repo_id=REPO_ID,
    repo_type="model",
)
print("✅ Updated README.md on Hugging Face")
