#!/usr/bin/env python3
"""
Upload MedGuard-AI / SAFE CAP+ Pre-trained Models to Hugging Face Hub
=====================================================================
Usage:
    python upload_to_hf.py
    or with arguments:
    python upload_to_hf.py --token <HF_TOKEN> --repo-name medguard-admet-neurosymbolic
"""

import os
import sys
import argparse
from pathlib import Path
from huggingface_hub import HfApi, create_repo

BACKEND_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BACKEND_DIR / "models"

MODEL_CARD_CONTENT = """---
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
1. **Cardiac $I_{Kr}$ hERG Channel Blockade** (Drug-induced QT-prolongation risk).
2. **Multi-Pathway Cellular & Endocrine Stress** (Tox21 12-endpoint panel).
3. **FDA Clinical Trial Toxicity Failures** (ClinTox benchmark).
4. **Blood-Brain Barrier Permeation** (BBBP CNS penetration).
5. **Hepatic Metabolic Clearance** ($mL/\\min/\\text{kg}$).

---

## 📊 Model Architectures & Benchmarks

| Endpoint | Architecture | Features | Benchmark / Dataset | Performance |
| :--- | :--- | :--- | :--- | :--- |
| **hERG Cardiotoxicity** | Random Forest ($n=300$) | 2048-bit ECFP4 (radius=2) | ChEMBL / TDC ($IC_{50} \\le 10\\,\\mu\\text{M}$) | **ROC-AUC: 0.8627**, Acc: 79.5% |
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
    repo_id="{repo_id}",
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
print(f"hERG Cardiotoxicity Probability: {prob:.4f}")
```

### 2. Loading the Dual-Stream GSATGINE PyTorch Model
```python
import torch
from huggingface_hub import hf_hub_download

ckpt_path = hf_hub_download(
    repo_id="{repo_id}",
    filename="dual_stream_clintox_s42.pt"
)

state_dict = torch.load(ckpt_path, map_location="cpu", weights_only=False)
print("✅ ClinTox Dual-Stream GSAT model loaded successfully.")
```

---

## 📜 Citation & References

```bibtex
@misc{patil2026medguard,
  title={MedGuard AI: A Neuro-Symbolic Clinical Medication Safety Platform},
  author={Patil, Gaurav},
  year={2026},
  publisher={Hugging Face},
  howpublished={\\url{https://huggingface.co/{repo_id}}}
}
```
"""


def main():
    parser = argparse.ArgumentParser(description="Upload MedGuard models to Hugging Face")
    parser.add_argument("--token", type=str, default=None, help="Hugging Face Write Token")
    parser.add_argument("--repo-name", type=str, default="medguard-admet-neurosymbolic", help="Model repo name")
    parser.add_argument("--private", action="store_true", help="Set repository to private")
    args = parser.parse_args()

    token = args.token or os.environ.get("HF_TOKEN")
    api = HfApi(token=token)

    try:
        user_info = api.whoami()
        username = user_info["name"]
        print(f" authenticated as: {username}")
    except Exception as e:
        print(f"❌ Not logged in to Hugging Face: {e}")
        print("\nPlease provide your Hugging Face write token:")
        print("  1. Get your token from: https://huggingface.co/settings/tokens (Role: Write)")
        print("  2. Run: export HF_TOKEN='your_token_here'")
        print("     or pass: python upload_to_hf.py --token 'your_token_here'\n")
        return 1

    repo_id = f"{username}/{args.repo_name}"
    print(f"\n🚀 Creating / Verifying repository: https://huggingface.co/{repo_id} ...")
    create_repo(
        repo_id=repo_id,
        repo_type="model",
        private=args.private,
        exist_ok=True,
        token=token
    )

    # 1. Upload Model Card README.md
    readme_text = MODEL_CARD_CONTENT.replace("{repo_id}", repo_id)
    api.upload_file(
        path_or_fileobj=readme_text.encode("utf-8"),
        path_in_repo="README.md",
        repo_id=repo_id,
        repo_type="model",
    )
    print("✅ Uploaded Model Card (README.md)")

    # 2. Files to upload
    files_to_upload = [
        "herg_rf_model.pkl",
        "herg_metrics.json",
        "dual_stream_tox21_s42.pt",
        "dual_stream_clintox_s42.pt",
        "dual_stream_bbbp_s42.pt",
        "attention_gin_scaffold_model.pth",
        "bbbp_gin_model.pth",
        "clintox_gin_model.pth",
        "clearance_gin_model.pth",
        "dual_stream_gsat.py",
        "gin_model.py",
        "mol_features.py",
        "conformal_predictor.py",
        "tox_engine.py",
    ]

    print("\n📦 Uploading model checkpoints and architecture code...")
    for filename in files_to_upload:
        file_path = MODELS_DIR / filename
        if file_path.exists():
            size_mb = file_path.stat().st_size / 1e6
            print(f"  Uploading {filename:<32} ({size_mb:5.2f} MB)...")
            api.upload_file(
                path_or_fileobj=str(file_path),
                path_in_repo=filename,
                repo_id=repo_id,
                repo_type="model",
            )
        else:
            print(f"  ⚠️ File not found: {filename}")

    # 3. Upload edge_export directory
    edge_dir = MODELS_DIR / "edge_export"
    if edge_dir.exists():
        print("\n📱 Uploading edge-optimized models (edge_export/)...")
        api.upload_folder(
            folder_path=str(edge_dir),
            path_in_repo="edge_export",
            repo_id=repo_id,
            repo_type="model",
        )
        print("✅ Edge models uploaded.")

    print(f"\n🎉 All models published successfully!")
    print(f"🔗 View your repository at: https://huggingface.co/{repo_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
