# MedGuard AI — Beyond the Pill Reminder 🛡️💊
> **"MedGuard doesn't just remind you to take pills. It tells you which pills are trying to kill you first."**

An open-source, regulatory-grade neuro-symbolic platform for **personalized medication management, multi-drug cardiotoxicity triage, and 21 CFR Part 11 caregiver coordination**.

Built for **ENIGMA 5.0 — GENESIS: BEYOND THE FUTURE**.

---

## 🎯 The Problem

Misunderstanding prescriptions and complex medication regimens leads to missed doses, wrong medication usage, and poor adherence. Patients struggle to read prescriptions, manage polypharmacy (multiple drugs), recognize medication-related risks (interactions, side effects, contraindications), and maintain consistency.

Most health apps are glorified alarm clocks that remind you to take a pill. **None of them evaluate whether that combination of pills could trigger cardiac arrest before you take them.**

---

## 🌟 The 4 Pillars of MedGuard AI

```
┌────────────────────────────────────────────────────────────────────────┐
│                              MEDGUARD AI                               │
├─────────────────────┬──────────────────────┬───────────────────────────┤
│  Pillar 1: Ingestion│  Pillar 2: Safety    │  Pillar 3: Adherence      │
│  - Multimodal Vision│  - Symbolic DDI      │  - Criticality Scoring    │
│  - Indian Brand Dict│  - hERG Cardiotox ML │  - 1-Click Verification   │
│  - Vernacular Audio │  - Calibrated 95% CI│  - Contextual Reminders   │
├─────────────────────┴──────────────────────┴───────────────────────────┤
│               Pillar 4: Caregiver Guardian Bridge                      │
│      - Real-Time Server-Sent Events (SSE) Escalation Stream            │
│      - 21 CFR Part 11 Append-Only Cryptographic Audit Trail (SHA-256)   │
└────────────────────────────────────────────────────────────────────────┘
```

### 1. Multimodal Rx Ingestion & Vernacular Triage
- Normalizes Indian brand names (e.g. *Ecosprin, Met-XL, Telma-H, Combiflam, Pan-D*) directly to active pharmaceutical ingredients and canonical **SMILES** strings.
- **Vernacular Audio Alerts**: Generates localized spoken audio in **Marathi (मराठी)**, **Hindi (हिंदी)**, and English for elderly and low-literacy patients.

### 2. Neuro-Symbolic Multi-Drug Safety Engine
- **Tier 1 (Symbolic Knowledge Rules)**: Instant microsecond detection of lethal drug-drug interactions (e.g., Warfarin + Amiodarone, Warfarin + NSAIDs, ARB + NSAID hypoperfusion).
- **Tier 2 (Machine Learning Cardiotoxicity)**: Evaluates molecular Morgan fingerprints against a trained **Random Forest hERG (IKr channel) model** (5-fold CV ROC-AUC: **0.8627** on 655 ChEMBL molecules) to catch drug-induced QT prolongation and fatal arrhythmia risks.
- **Tier 3 (Calibrated Uncertainty)**: Replaces raw black-box scores with **95% intervals derived from empirical nonconformity quantiles** computed on a held-out molecule set (`backend/models/calibration_quantiles.json`). These are empirical bounds, not prospective clinical guarantees.

### 3. Smart Criticality-Based Adherence
- Stratifies medications into **HIGH** (Anticoagulants, Antiarrhythmics, Insulins), **MEDIUM** (Antihypertensives, Antibiotics), and **LOW** (Vitamins, PPIs).
- Missing a multivitamin logs a routine note; **missing a high-criticality anticoagulant immediately escalates to the caregiver**.

### 4. Caregiver Guardian Bridge & 21 CFR Part 11 Audit Trail
- **Dual-Persona Dashboard**: Instant toggle between an ultra-accessible **Patient Portal** and an analytical **Caregiver Guardian Dashboard**.
- **Real-Time Escalation**: Server-Sent Events (SSE) stream instant audio and visual alert banners to caregivers upon critical missed doses.
- **21 CFR Part 11 & ALCOA+ Compliance**: Append-only SQLite WAL database where database triggers strictly reject `UPDATE` and `DELETE`. Each record is linked via `SHA-256(prev_hash + data)` with HMAC digital signatures for verifiable auditability.

---

## 🏗️ System Architecture

```
   [ Patient / Doctor ]
             │
             ▼
   [ Prescription Scan ]
             │
             ▼
   [ Indian Brand-to-SMILES Dict ] ──▶ (Ecosprin -> Aspirin -> SMILES)
             │
             ├─────────────────────────────────────────────────┐
             ▼                                                 ▼
   [ Neuro-Symbolic Safety Engine ]                   [ Adherence Engine ]
   ├── Tier 1: Symbolic DDI Rules                     ├── Dose Scheduling
   ├── Tier 2: hERG ML Cardiotoxicity (ROC-AUC 0.86)  └── Criticality Triage
   └── Tier 3: Holdout-calibrated 95% Intervals                 │
             │                                                 │
             └───────────────────────┬─────────────────────────┘
                                     ▼
                      [ 21 CFR Part 11 Audit Trail ]
                      (SQLite WAL + SHA-256 Hash Chaining)
                                     │
                    ┌────────────────┴────────────────┐
                    ▼                                 ▼
         [ Patient Mobile Portal ]         [ Caregiver Guardian ]
         • Vernacular Audio Playback       • Real-Time Alert Stream
         • 1-Click Dose Verification       • Cryptographic Ledger
```

---

## 🚀 Quickstart Guide

> **Demo-ready web app:** the public landing page (`/landing`) opens the live product, shows real
> in-app screenshots, and includes an interactive drug-clash sandbox. See [`DEPLOYMENT.md`](DEPLOYMENT.md)
> for branch, build, publishing, physical bottle label, and secret-handling instructions.

### Prerequisites
- Python 3.10+ (3.12 recommended; PyTorch + PyTorch Geometric required for the GNN models)
- Node.js 18+

> **Exhibition note:** always launch from the repository root (`backend/` + `frontend/`).
> The former `ciia_6_submission/code/` snapshot has been removed to prevent demo drift;
> `ciia_6_submission/run_ciia_demo.sh` now points at the live root by default.

### 1. Start Backend Server
```bash
cd backend
# Using existing environment or venv:
python app.py
# Server runs on http://localhost:5000
```

### 2. Start Frontend UI
```bash
cd frontend
npm install
npm run dev
# Vite runs on http://localhost:5173
```

### 3. Verify the install
```bash
python3 -m unittest discover -s backend/tests   # auth, risk rules, signed QR, safety orchestrator
cd frontend && npm run build                    # zero broken imports after dead-code pruning
curl http://localhost:5000/api/health
curl http://localhost:5000/api/audit/verify
```

### 4. Recalibrate uncertainty bounds (optional)
```bash
python3 backend/scripts/calibrate_conformal.py
# Rewrites backend/models/calibration_quantiles.json from the held-out local datasets.
```

---

## 🎭 The 3-Minute Hackathon Demo Script

- **0:00 - 0:30 (The Hook)**:
  *"Over 40% of elderly cardiac patients suffer adverse events due to polypharmacy. Most apps are reminder alarms. MedGuard AI evaluates molecular cardiotoxicity and catches lethal interactions before the patient swallows the pill."*
- **0:30 - 1:15 (Live Prescription Ingestion)**:
  - Load Mrs. Sunita Kulkarni (68y, Post-CABG on Warfarin + Amiodarone + Met-XL + Combiflam).
  - Click **"🔊 मराठीत ऐका"** -> Real-time Marathi audio speaks warning about internal bleeding.
- **1:15 - 2:00 (Neuro-Symbolic & Conformal Engine)**:
  - Show Warfarin + Amiodarone interaction warning card.
  - Highlight the live hERG cardiotoxicity probability (Warfarins + Combiflam currently evaluates to ~0.67) with its holdout-calibrated 95% interval.
- **2:00 - 2:40 (Caregiver Real-Time Escalation & 21 CFR Part 11)**:
  - Switch to **Caregiver Guardian** tab.
  - Click *"Missed Dose"* on Warfarin.
  - Live red banner flashes on Caregiver screen with phone call escalation recommendation.
  - Click **"Verify Ledger Integrity"** -> Green badge: **"ALL_RECORDS_VERIFIED_AND_INTACT (21 CFR Part 11-aligned, ALCOA+ tamper-evident prototype)"**.
- **2:40 - 3:00 (Closing)**:
  *"MedGuard AI bridges patient literacy, caregiver vigilance, and computational pharmacology. Thank you."*
