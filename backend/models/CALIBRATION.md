# Conformal calibration provenance

`models/calibration_quantiles.json` is **not hand-written**. It was generated
by running the shipped model checkpoints on real held-out labelled molecules
with `scripts/calibrate_conformal.py`. This file records exactly how, so the
numbers can be reproduced or replaced rather than guessed.

## How the shipped file was produced

Command (all flags are the script defaults, so a bare invocation is enough to
reproduce the split; `generated_at` is the only field that changes):

```bash
python3 backend/scripts/calibrate_conformal.py \
  --alpha 0.05 --seed 42 --holdout 0.25 --cap 200 \
  --output backend/models/calibration_quantiles.json
```

Recorded metadata in the JSON: `calibration_version` `v2.0.0`,
`generated_at` `2026-11-28T17:55:20+00:00`, `source` `local_moleculenet_holdout`.

### Labeled data and checkpoints

| Endpoint | Labeled file in `backend/models/calibration_data/` | Checkpoint in `backend/models/` |
| --- | --- | --- |
| `herg_ic50` | `herg_fingerprints.npz` (`fingerprints`, `activity` arrays) | `herg_rf_model.pkl` |
| `tox21` | `tox21.csv` (`smiles` + 12 task labels) | `dual_stream_tox21_s42.pt` |
| `clintox` | `clintox.csv` (`smiles` + `FDA_APPROVED`, `CT_TOX`) | `dual_stream_clintox_s42.pt` |
| `bbbp` | `bbbp.csv` (`smiles` + `p_np`) | `dual_stream_bbbp_s42.pt` |

The CSVs are local copies of MoleculeNet Tox21 / ClinTox / BBBP labels; the
`.npz` contains Morgan fingerprints and binary hERG activity labels.

### Split and scoring

- Deterministic split: `numpy.random.default_rng(42).permutation(n)`, taking
  the first `ceil(0.25 * n)` rows, capped at **200 molecules per endpoint**
  (`--cap 200`, runtime bound). Molecules outside that holdout are not used
  for calibration.
- For every molecule, non-conformity is `1 - p(true class)`, where `p` is the
  shipped model's predicted probability for the observed label.
- Finite-sample corrected `(1 - alpha)` quantile with `alpha = 0.05`:

  ```
  k = ceil((n + 1) * (1 - alpha))
  q_hat = quantile(scores, k / n)
  ```

- Multi-task GNN endpoints pool scores across tasks and report a conservative
  endpoint `q_hat = max(task q_hat)`. Per-task values stay under `endpoints.<name>.tasks`.
  `clintox` uses `CT_TOX` and `bbbp` uses `p_np` as the primary task displayed at
  the top level.

### Values actually measured (copied from the shipped JSON, not estimated)

| Endpoint | `q_hat` | pooled `n` | empirical coverage |
| --- | ---: | ---: | ---: |
| `herg_ic50` | 0.286996 | 164 | 0.9573 |
| `tox21` | 0.917823 | 1941 | 0.9845 |
| `clintox` | 0.495824 | 400 | 0.9575 |
| `bbbp` | 0.313669 | 200 | 0.9550 |

`n` is the number of scored label/task pairs (e.g. Tox21: ~162 holdout
molecules × up to 12 tasks after filtering missing labels; ClinTox: 200 × 2),
not the number of molecules. Empirical coverage is the fraction of holdout
scores `<= q_hat`, computed by the script — it is an observation on this
holdout, not a promise for new data.

## Caveat — read this before trusting an interval

The shipped checkpoints may have seen these molecules during training. The
scores above are therefore **empirical**, measured on a local split, and are
**not prospective clinical guarantees** of 95% coverage on unseen chemistry.
The application surfaces this same caveat as `calibration_quantiles.json`'s
`caveat` field. Do not present conformal bounds as validated clinical decision
limits without an external calibration study.

## Recalibrating with a truly external dataset

1. Assemble a labeled folder with the same file names/schemas as
   `backend/models/calibration_data/`: `herg_fingerprints.npz`, `tox21.csv`,
   `clintox.csv`, `bbbp.csv`. Ensure it is genuinely external — molecules
   disjoint from the checkpoint training sets and, ideally, from a different
   time period/source — so no molecule leakage inflates coverage.
2. Run the CLI with the alternate folder and an explicit output path:

   ```bash
   python3 backend/scripts/calibrate_conformal.py \
     --dataset-dir /path/to/external_labels \
     --alpha 0.05 --cap 200 \
     --output /path/to/calibration_quantiles.json
   ```

   `--dataset-dir` is an alias for `--data-dir`; omitting both keeps the
   reproducible defaults above. The script fails loudly on missing files or
   missing labels rather than inventing a quantile.
3. Inspect the generated `q_hat`, `n` and `empirical_coverage` for every
   endpoint and task. Raise `--cap` (or use all rows with `--cap 0`) for a
   tighter estimate, and re-check that empirical coverage is near `1 - alpha`.
4. To activate the new table, replace
   `backend/models/calibration_quantiles.json` with the generated file (the
   loader reads that path by default), or pass the custom path to
   `conformal_predictor.load_calibration_quantiles(path=...)` /
   `UnifiedToxEngine.load_calibration_quantiles(path=...)` in code. Restart the
   process because the loader is cached.
5. Re-run `python3 -m unittest discover -s backend/tests` and record which
   external dataset produced the file; never edit `q_hat` by hand.
