# SAFE CAP⁺ — Product Vision & Real-Time Operating Model

## 1. The idea in one sentence

A child-resistant medicine bottle becomes an active guardian: one scan identifies the exact
patient and regimen, the platform checks every ingredient against clinical rules and molecular
models **before** a dose is taken, and a missed critical dose reaches a trusted caregiver in
seconds, with every action recorded in a tamper-evident ledger.

## 2. Who it serves

| Person | Job to be done | What they see |
|---|---|---|
| Elderly patient (65+) | “Tell me what to take now, in my language, without jargon.” | Giant dose cards, one green *I have taken this pill now* button, Listen Voice, pill countdown |
| Low-literacy patient | “Read it out, don’t make me read.” | Marathi / Hindi / English speech + spoken confirmation |
| Caregiver | “Tell me immediately when a critical dose is missed.” | Own monitoring view, patient roster, escalation banner, one-tap call |
| Clinician / pharmacist | “Show me the evidence before I override a regimen.” | DDI rules with evidence fields, molecular profiles, applicability-domain flag, audit history |

## 3. Real-time clinical loop (what actually runs)

```
Bottle QR (signed) ──► ?rx=... ──► patient + regimen
        │
        ▼
Ingredient resolution (brand → generics → SMILES)
        │
        ├── Tier 1  deterministic DDI + duplicate-therapy rules (evidence-tagged)
        ├── Tier 2  hERG RF + Tox21/ClinTox/BBBP GNNs, per ingredient
        ├── Tier 3  empirical 95% intervals + applicability-domain guard
        └── Tier 4  patient context (eGFR, liver, age, INR, genotype, pregnancy, OTC)
        │
        ▼
Plain-language warning + vernacular audio  ──► patient acts (1 click or voice)
        │
        ▼
Critical miss ──► audit event (SHA-256 chain) ──► Firebase RTDB + SSE/Redis fan-out ──► caregiver
```

**Latency budget that matters in practice:** ingredient resolution < 10 ms, cached regimen
analysis < 20 ms, cold molecular pass < 200 ms, caregiver banner < 1 s after the miss is logged.
These are engineering targets, not measured guarantees; measure them with the pre-flight script
before a demo.

## 4. Practical operating modes

| Mode | When | Behaviour |
|---|---|---|
| Connected | Wi-Fi/LAN with backend reachable | Live models, SSE/Redis + Firebase alerts, server audit ledger |
| Demo (`?demo=1`) | Exhibition booth, flaky network | Forces on-device edge fallback, shows **Offline Cached Mode** badge, no false “live neural pass” claim |
| Offline PWA | No server at all | Cached app shell + AES-GCM IndexedDB record; alerts are local-only until reconnect |

## 5. Safety boundaries (non-negotiable)

- An out-of-applicability-domain molecule is **never** presented as a validated prediction.
- OpenFDA data is labelled as spontaneous reports: signals, not incidence or causality.
- Combination products are screened **ingredient by ingredient**; duplicate paracetamol is blocked.
- Conversational Copilot only explains deterministic findings; it never authors a safety verdict.
- Every patient-data GET is scoped to the authenticated identity (patient, linked caregiver, or clinician/admin).
- The ledger is tamper-evident and 21 CFR Part 11-**aligned**; it is not an FDA-certified device.

## 6. Success metrics to instrument next

1. **Clinical:** % of warnings that carry a real citation; OOD refusal rate; calibration coverage drift.
2. **Adherence:** median time from missed dose to caregiver banner; % of critical misses acknowledged.
3. **Usability:** task completion for a 68-year-old without assistance; voice-confirmation success rate.
4. **Reliability:** uptime of SSE fan-out across >1 worker; offline-to-online reconciliation errors.
5. **Engineering:** p95 `/api/safety/analyze` latency; E2E green rate on every push.

## 7. Honors and limits

The platform is a research/exhibition prototype. Formal clinical validation, a prospective
calibration cohort, electronic signatures, retention/SOP controls, and a registered quality
system are required before any regulated clinical use. The roadmap in `docs/TESTING.md` and
`DEPLOYMENT.md` covers what can be verified locally; external certification cannot be produced
by code alone.
