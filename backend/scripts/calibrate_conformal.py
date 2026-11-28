#!/usr/bin/env python3
"""
Real split-conformal calibration for the shipped MedGuard toxicity models.

Computes classification non-conformity scores ``1 - p(true_class)`` on a
deterministic held-out portion of the *local labelled* MoleculeNet / hERG data
(seed 42, ~25% holdout, capped per endpoint for runtime) and stores the
finite-sample corrected (1-alpha) quantiles::

    q_hat = quantile(scores, ceil((n + 1) * (1 - alpha)) / n)

The shipped checkpoints may have seen these molecules during training, so the
reported empirical coverage is honest but is NOT a prospective clinical
guarantee. No numbers are invented: every q_hat in the output JSON comes from
running the actual shipped model on real held-out labels.

Usage::

    python3 backend/scripts/calibrate_conformal.py [--cap 200] [--alpha 0.05]

To recalibrate against a different *labelled* dataset folder (same file names
and schemas as ``models/calibration_data/``)::

    python3 backend/scripts/calibrate_conformal.py \
        --dataset-dir /path/to/external_labels \
        --output /path/to/calibration_quantiles.json

``--dataset-dir`` is an alias of ``--data-dir``; both select the folder that
holds ``herg_fingerprints.npz``, ``tox21.csv``, ``clintox.csv`` and ``bbbp.csv``.
See ``models/CALIBRATION.md`` for the provenance and caveats of the shipped file.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

BACKEND_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BACKEND_DIR / "models"
DATA_DIR = MODELS_DIR / "calibration_data"
if str(MODELS_DIR) not in sys.path:
    sys.path.insert(0, str(MODELS_DIR))

DEFAULT_CAVEAT = (
    "checkpoints may have seen these molecules during training; intervals are "
    "empirical, not prospective clinical guarantees"
)

TOX21_COLUMNS = [
    "NR-AR", "NR-AR-LBD", "NR-AhR", "NR-Aromatase", "NR-ER", "NR-ER-LBD",
    "NR-PPAR-gamma", "SR-ARE", "SR-ATAD5", "SR-HSE", "SR-MMP", "SR-p53",
]
CLINTOX_COLUMNS = ["FDA_APPROVED", "CT_TOX"]
BBBP_COLUMNS = ["p_np"]


# ---------------------------------------------------------------------------
# Conformal math (shared by every endpoint)
# ---------------------------------------------------------------------------
def finite_sample_q_hat(scores: Sequence[float], alpha: float) -> Optional[float]:
    """Finite-sample corrected (1-alpha) quantile of nonconformity scores."""
    arr = np.asarray(scores, dtype=float)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return None
    n = arr.size
    q_level = min(1.0, math.ceil((n + 1) * (1.0 - float(alpha))) / n)
    return float(np.quantile(arr, q_level))


def nonconformity(y_true: np.ndarray, p_positive: np.ndarray) -> np.ndarray:
    """Classification score 1 - p(true class)."""
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(p_positive, dtype=float)
    p_true = np.where(y == 1, p, 1.0 - p)
    return 1.0 - p_true


def summarize(scores: Sequence[float], q_hat: Optional[float], alpha: float) -> Dict[str, Any]:
    arr = np.asarray(scores, dtype=float)
    arr = arr[np.isfinite(arr)]
    if q_hat is None or arr.size == 0:
        return {"q_hat": None, "n": 0, "empirical_coverage": None}
    return {
        "q_hat": round(float(q_hat), 6),
        "n": int(arr.size),
        "empirical_coverage": round(float(np.mean(arr <= q_hat + 1e-12)), 4),
        "mean_nonconformity": round(float(np.mean(arr)), 6),
        "alpha": float(alpha),
    }


def holdout_indices(n_total: int, seed: int, holdout_fraction: float,
                    cap: int) -> np.ndarray:
    """Deterministic calibration split: shuffled indices, capped at ``cap``."""
    rng = np.random.default_rng(seed)
    perm = rng.permutation(n_total)
    n_hold = int(math.ceil(n_total * holdout_fraction))
    if cap > 0:
        n_hold = min(n_hold, cap)
    return perm[:min(n_total, n_hold)]


# ---------------------------------------------------------------------------
# hERG random forest (Morgan fingerprints from the labelled npz)
# ---------------------------------------------------------------------------
def calibrate_herg(alpha: float, seed: int, holdout: float, cap: int,
                   data_dir: Path) -> Dict[str, Any]:
    import joblib

    npz_path = data_dir / "herg_fingerprints.npz"
    model_path = MODELS_DIR / "herg_rf_model.pkl"
    if not npz_path.exists() or not model_path.exists():
        raise FileNotFoundError(f"Required hERG inputs missing: {npz_path}, {model_path}")

    with np.load(str(npz_path), allow_pickle=True) as data:
        features = np.asarray(data["fingerprints"], dtype=np.float32)
        labels = np.asarray(data["activity"], dtype=int)

    idx = holdout_indices(len(labels), seed, holdout, cap)
    model = joblib.load(str(model_path))
    probs = np.asarray(model.predict_proba(features[idx])[:, 1], dtype=float)
    scores = nonconformity(labels[idx], probs)
    q_hat = finite_sample_q_hat(scores, alpha)
    summary = summarize(scores, q_hat, alpha)
    summary.update({
        "endpoint_type": "classification",
        "positive_class": "hERG active (QT liability)",
        "model": model_path.name,
        "feature_source": npz_path.name,
        "split": {"seed": seed, "holdout_fraction": holdout, "cap": cap},
    })
    return summary


# ---------------------------------------------------------------------------
# Dual-stream GSAT GNN endpoints (Tox21 / ClinTox / BBBP)
# ---------------------------------------------------------------------------
def load_gnn(checkpoint: str, num_tasks: int):
    import torch
    from dual_stream_gsat import DualStreamGSATGINE

    model = DualStreamGSATGINE(num_tasks=num_tasks, hidden_dim=256, num_layers=4)
    state = torch.load(str(MODELS_DIR / checkpoint), map_location="cpu", weights_only=False)
    model.load_state_dict(state, strict=False)
    model.eval()
    return model, torch


def gnn_probabilities(model, torch, smiles_values: Sequence[str]) -> np.ndarray:
    from dual_stream_gsat import mol_to_dual_stream_data

    rows: List[List[float]] = []
    with torch.no_grad():
        for smiles in smiles_values:
            data = mol_to_dual_stream_data(str(smiles))
            if data is None:
                rows.append([float("nan")] * model.num_tasks)
                continue
            logits = model(data, sample=False)
            probs = torch.sigmoid(logits)[0].tolist()
            rows.append([float(p) for p in probs])
    return np.asarray(rows, dtype=float)


def calibrate_gnn_endpoint(
    csv_name: str,
    checkpoint: str,
    columns: Sequence[str],
    alpha: float,
    seed: int,
    holdout: float,
    cap: int,
    data_dir: Path,
    primary_task: Optional[str] = None,
) -> Dict[str, Any]:
    import pandas as pd

    csv_path = data_dir / csv_name
    if not csv_path.exists():
        raise FileNotFoundError(f"Calibration CSV missing: {csv_path}")
    frame = pd.read_csv(str(csv_path))
    if "smiles" not in frame.columns:
        raise ValueError(f"{csv_name} has no 'smiles' column")

    idx = holdout_indices(len(frame), seed, holdout, cap)
    subset = frame.iloc[idx]
    model, torch = load_gnn(checkpoint, len(columns))
    probs_matrix = gnn_probabilities(model, torch, subset["smiles"].tolist())

    tasks: Dict[str, Any] = {}
    pooled_scores: List[float] = []
    for task_i, column in enumerate(columns):
        if column not in subset.columns:
            continue
        labels = pd.to_numeric(subset[column], errors="coerce").to_numpy(dtype=float)
        p = probs_matrix[:, task_i]
        mask = np.isfinite(labels) & np.isfinite(p)
        if not mask.any():
            continue
        scores = nonconformity(labels[mask], p[mask])
        pooled_scores.extend(scores.tolist())
        task_summary = summarize(scores, finite_sample_q_hat(scores, alpha), alpha)
        task_summary["positive_class"] = f"{column} == 1"
        tasks[column] = task_summary

    if not tasks:
        raise ValueError(f"No labelled calibration rows found for {csv_name}")

    # Endpoint-level q_hat is conservative: maximum across tasks. For
    # ClinTox the primary task is CT_TOX (clinical-trial toxicity failure),
    # which is the probability tox_engine applies conformal bounds to.
    primary = primary_task or max(tasks, key=lambda k: tasks[k]["q_hat"] or 0.0)
    primary_summary = tasks[primary]
    top = dict(primary_summary)
    top["q_hat"] = max(
        float(v["q_hat"]) for v in tasks.values() if v["q_hat"] is not None
    )
    top["empirical_coverage"] = round(
        float(np.mean(np.asarray(pooled_scores) <= top["q_hat"] + 1e-12)), 4
    )
    top["n"] = len(pooled_scores)
    top["endpoint_type"] = "classification"
    top["primary_task"] = primary
    top["q_hat_policy"] = "conservative max over tasks; per-task q_hat in 'tasks'"
    top["model"] = checkpoint
    top["feature_source"] = csv_name
    top["split"] = {"seed": seed, "holdout_fraction": holdout, "cap": cap}
    top["tasks"] = tasks
    return top


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--holdout", type=float, default=0.25)
    parser.add_argument("--cap", type=int, default=200,
                        help="max holdout molecules per endpoint (runtime bound)")
    parser.add_argument(
        "--data-dir", "--dataset-dir", dest="data_dir", type=Path,
        default=DATA_DIR,
        help="folder with labelled calibration files (default: models/calibration_data)",
    )
    parser.add_argument("--models-dir", type=Path, default=MODELS_DIR)
    parser.add_argument("--output", type=Path,
                        default=MODELS_DIR / "calibration_quantiles.json")
    args = parser.parse_args(argv)

    endpoints: Dict[str, Any] = {}
    endpoints["herg_ic50"] = calibrate_herg(
        args.alpha, args.seed, args.holdout, args.cap, args.data_dir
    )
    endpoints["tox21"] = calibrate_gnn_endpoint(
        "tox21.csv", "dual_stream_tox21_s42.pt", TOX21_COLUMNS,
        args.alpha, args.seed, args.holdout, args.cap, args.data_dir,
    )
    endpoints["clintox"] = calibrate_gnn_endpoint(
        "clintox.csv", "dual_stream_clintox_s42.pt", CLINTOX_COLUMNS,
        args.alpha, args.seed, args.holdout, args.cap, args.data_dir,
        primary_task="CT_TOX",
    )
    endpoints["bbbp"] = calibrate_gnn_endpoint(
        "bbbp.csv", "dual_stream_bbbp_s42.pt", BBBP_COLUMNS,
        args.alpha, args.seed, args.holdout, args.cap, args.data_dir,
        primary_task="p_np",
    )

    payload = {
        "alpha": float(args.alpha),
        "calibration_version": "v2.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "local_moleculenet_holdout",
        "caveat": DEFAULT_CAVEAT,
        "method": (
            "split conformal classification; nonconformity = 1 - p(true class); "
            "q_hat = quantile(scores, ceil((n+1)(1-alpha))/n)"
        ),
        "seed": int(args.seed),
        "holdout_fraction": float(args.holdout),
        "endpoint_cap": int(args.cap),
        "endpoints": endpoints,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=False)
        fh.write("\n")

    for name, info in endpoints.items():
        print(
            f"{name:10s} q_hat={info['q_hat']:.6f}  n={info['n']:4d}  "
            f"empirical_coverage={info['empirical_coverage']:.4f}"
        )
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
