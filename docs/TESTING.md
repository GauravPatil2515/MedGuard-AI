# Testing & Booth Pre-Flight

This project has two automated layers:

1. **Backend unit tests** — 33 `unittest` cases covering auth, access control, signed QR, risk rules, and the safety orchestrator.
2. **Frontend end-to-end tests** — Playwright driving the real app in system Google Chrome.

Run all commands from the repository root unless a step says otherwise.

## 1. Unit tests (33)

```bash
python3 -m unittest discover -s backend/tests
# equivalent pytest runner:
python3 -m pytest backend/tests -q
```

Expected: 33 tests pass. These tests do not need the Flask server running.

## 2. Production build

```bash
cd frontend
npm install
npm run build
```

Expected: Vite completes with no unresolved imports. `npm run lint` is also available.

## 3. End-to-end tests

Playwright uses the installed Google Chrome (`channel: 'chrome'`), so no Playwright browser download is required. The config lives at `frontend/playwright.config.js`; it starts Vite on `http://127.0.0.1:5173` (reusing an already-running dev server) with a 60-second startup timeout. Failures produce a screenshot, and retries produce a trace.

```bash
cd frontend
npm run test:e2e                 # headless, line-by-line console in CI
npm run test:e2e -- --reporter=line
npm run test:e2e:ui              # interactive UI for debugging selectors
```

Useful filters:

```bash
npm run test:e2e -- --grep "jury flow"
npm run test:e2e -- e2e/offline_mode.spec.js
```

### What E2E covers

`e2e/demo_flow.spec.js` walks the exact jury path:

- UI sign-in as `demo@medguard.ai` / `MedGuard2026!` (Quick Demo Access button, with the login form as fallback).
- Dashboard renders **Today's Pills**, at least one dose card, and the **I HAVE TAKEN THIS PILL NOW** action.
- Clicking the dose action removes that pending action, adds a **Dose Logged as Taken** state, and changes the adherence summary.
- Safety is reached through **Clinical Suite → Molecular Safety → Back to DDI Safety** (direct `/safety` is a last-resort fallback); a risk panel or safe-state panel must render.
- **Family Caregiver** renders its caregiver/adherence panel.
- **Clinical Suite → 21 CFR Part 11 Audit Ledger** opens the modal and shows audit rows — **skipped when `/api/health` is unreachable** (offline mode has only a local edge ledger).
- `/landing` renders the hero headline and the interactive DDI sandbox; changing presets swaps in the matching plain-language warning and advice.

`e2e/offline_mode.spec.js` opens `/?demo=1`, blocks all `/api/**` requests, signs in if the auth screen appears, and asserts the app renders with the on-device provenance label **Offline Cached Mode (Rule-Based Fallback)** while never showing the **Live Neural Forward Pass** claim.

Both specs force `localStorage.mg_demo_mode = '1'` so the on-device record stays stable across client-side navigation. The app UI language is switched to English in the tests because headings are localized by default (Marathi).

### Recorded local run

Final verification with the Flask backend **running**: **6 passed, 0 skipped** (the audit-ledger case ran against the real API). With the backend stopped the same suite reports **5 passed, 1 skipped**; the skip is the audit-ledger case, which correctly treats `ECONNREFUSED` on `127.0.0.1:5000` as offline mode. Vite proxy connection warnings in that state are expected because the app switches to its on-device fallback. No browser/permission failures occurred with `/usr/bin/google-chrome`.

If Chrome is unavailable in another environment, install it or point `channel` in `frontend/playwright.config.js` at an installed browser; do not treat a skipped/failed E2E run as a pass.

## 4. Manual booth pre-flight (about 3 minutes)

Use the same laptop and browser that will be at the booth.

1. **Environment**
   - Optional backend: `python3 backend/app.py` then confirm `curl http://localhost:5000/api/health` returns JSON with `"status": "healthy"`. If it does not, the app still works in on-device demo mode.
   - Frontend: `cd frontend && npm run dev` (or serve the built `dist/`).
   - Open `http://127.0.0.1:5173/?demo=1` in Google Chrome.

2. **Sign in** — click **Sign in as Mrs. Sumitra Kulkarni (Patient)** (or enter `demo@medguard.ai` / `MedGuard2026!`). Confirm the header shows the patient name and a demo/offline badge.

3. **Dashboard** — confirm **Today's Pills**, dose cards, and **I HAVE TAKEN THIS PILL NOW**. Click one pending dose; confirm it becomes **Dose Logged as Taken** and the adherence percentage/text updates.

4. **Safety** — open **Clinical Suite → Molecular Safety (GNNs)**, then **Back to DDI Safety**. Confirm either a plain-language warning card (`DO NOT TAKE TOGETHER` / `CLOSE MONITORING REQUIRED`) or the **All Clear — No Safety Concerns** panel.

5. **Caregiver** — click **Family Caregiver**. Confirm the caregiver card, **Medication Adherence**, and **Today's Activity** (or the explicit offline notice if the backend is down).

6. **Audit (backend only)** — open **Clinical Suite → 21 CFR Part 11 Audit Ledger**. Confirm the modal, verification banner, and at least one ledger row. If the backend is offline, note that the server ledger is intentionally unavailable; do not claim it was verified.

7. **Landing / DDI sandbox** — open **Clinical Suite → Clinical Architecture**. Confirm the **Know before the first dose** hero, choose **Warfarin + Combiflam** and **Warfarin + Amiodarone**, and read the plain-language "What this means" and "What to do" warnings.

8. **Provenance check** — while in demo/offline mode, the Molecular Safety screen must say **Offline Cached Mode (Rule-Based Fallback)**, never **Live Neural Forward Pass Verified**.

9. **Before the doors open** — rerun `npm run build` and `npm run test:e2e -- --reporter=line` after any last-minute UI edit, and record the pass/skip counts in the booth notes.
