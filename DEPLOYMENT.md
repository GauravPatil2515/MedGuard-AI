# SAFE CAP⁺ / MedGuard AI — Deployment & Demo Readiness

## 1. Branches and source of truth

- **Live branch:** `Atharva` on `https://github.com/GauravPatil2515/MedGuard-AI`
- **Backend source of truth:** `backend/` (the former `ciia_6_submission/code/` snapshot was removed)
- **Frontend source of truth:** `frontend/`
- **Web app:** `https://safecap-medguard.web.app` (Firebase Hosting site `safecap-medguard`, project `latex-ai-20ca1`)
- **Local runner:** `ciia_6_submission/run_ciia_demo.sh` (points at the repository root)

## 2. Local exhibition setup

```bash
# Terminal 1
cd backend && python3 app.py            # http://127.0.0.1:5000

# Terminal 2
cd frontend && npm ci && npm run dev    # http://localhost:5173

# One-command alternative
bash ciia_6_submission/run_ciia_demo.sh
```

Demo accounts: `demo@medguard.ai` / `MedGuard2026!` (patient), `admin@medguard.ai` / `MedGuard2026!` (admin).

## 3. Verification before every demo

```bash
python3 -m unittest discover -s backend/tests
cd frontend && npm run build
curl http://localhost:5000/api/health
curl http://localhost:5000/api/audit/verify
```

Expected: all tests green, zero broken imports, six healthy subsystems, and
`ALL_RECORDS_VERIFIED_AND_INTACT` for the SQLite WAL audit ledger.

## 4. Publishing the web app

```bash
cd frontend && npm run build
cd .. && firebase deploy --only hosting
```

`firebase.json` serves `frontend/dist` with SPA rewrites, immutable caching for
hashed `assets/*`, and `no-cache` for `sw.js` / `manifest.webmanifest` so PWA
updates are not blocked.

## 5. Physical bottle exhibit

1. Print `ciia_6_submission/PRINTABLE_BOTTLE_LABEL_AND_QR.html` at 100% scale (label is 4.00″ × 2.30″).
2. Wrap it around an empty child-resistant pill bottle.
3. Both printed QR codes are real, high-density (error correction H) PNGs:
   - `?rx=MG-2026-8841` opens the patient medication profile on the deployed site.
   - `?audit=MG-2026-8841` opens the audit ledger modal (after login).
4. Test both with a physical phone camera before the exhibition.

## 6. Secrets and configuration

Copy `.env.example` to `.env` and set real values for `MEDGUARD_JWT_SECRET`,
`PHARMAGUARD_AUDIT_SECRET`, `FIREBASE_*`, and optional OCR keys. The repository
contains no live credentials: Hugging Face publishing scripts read `HF_TOKEN`
from the environment, and `.env` is git-ignored.

## 7. Honest scope notes

- The audit ledger is **21 CFR Part 11-aligned and tamper-evident**, not an FDA-certified device.
- Conformal intervals are **empirical holdout bounds** (`backend/models/calibration_quantiles.json`);
  shipped checkpoints may have seen the calibration molecules during training.
- Push notifications are delivered through SSE + Firebase RTDB; FCM is used only
  when `FCM_SERVER_KEY` is configured, otherwise the status is `SKIPPED_NO_CREDENTIAL`.
- The offline PWA mode is explicitly labelled "Offline Cached Mode (Rule-Based Fallback)"
  and does not claim a live neural forward pass.
