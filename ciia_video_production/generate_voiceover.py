import os
from gtts import gTTS

OUT_DIR = "/home/gaurav/Desktop/gaurav code /Project/MedGuard-AI/ciia_video_production/audio"
os.makedirs(OUT_DIR, exist_ok=True)

# 8 High-impact scenes aligned with CIIA-6 requirements:
# 1. Hook & Polypharmacy Crisis
# 2. SAFE CAP+ Solution & Hardware USP
# 3. Smart QR & Zero-Jargon Ingestion
# 4. Regional Marathi/Hindi Vernacular Guidance
# 5. Deep Learning Molecular Safety & hERG Engine
# 6. Real-Time Caregiver Bridge & Escalation
# 7. 21 CFR Part 11 Regulatory Audit Ledger
# 8. Commercialization, Scalability & CIIA Outro

scenes = [
    {
        "id": "scene1_hook",
        "text": "Every single day in India, millions of elderly patients take five or more daily medicines. Current apps are just glorified alarm clocks. They remind you to take a pill, but none of them warn you if taking that combination could trigger sudden cardiac arrest or internal bleeding.",
        "lang": "en"
    },
    {
        "id": "scene2_solution",
        "text": "Introducing SAFE CAP PLUS, the world's first cyber-physical medication safety system. We combine child-resistant push-and-turn bottle caps with sub-fifty paisa dynamic thermal QR labels, giving every bottle active intelligence with zero costly electronics.",
        "lang": "en"
    },
    {
        "id": "scene3_ingestion",
        "text": "Elderly patients never type drug names. A single tap of the phone camera scans the cryptographic cap label, instantly loading their verified prescription schedule into a clean, zero-jargon interface.",
        "lang": "en"
    },
    {
        "id": "scene4_vernacular",
        "text": "Accessibility is our core mission. SAFE CAP PLUS translates complex clinical leaflets into clear, spoken instructions in Marathi, Hindi, and English.",
        "lang": "en"
    },
    {
        "id": "scene4_vernacular_sample",
        "text": "सावधान. वॉरफेरिन सोबत कॉम्बीफ्लॅम घेऊ नका. पोटात रक्तस्राव होण्याचा तीव्र धोका आहे.",
        "lang": "mr"
    },
    {
        "id": "scene5_ai_engine",
        "text": "Under the hood operates a validated deep learning pharmacology stack: a 2048-bit Morgan Fingerprint Random Forest model with an ROC-AUC of 0.8627 screening for hERG cardiac channel blockage, dual-stream graph neural networks for Tox21 and ClinTox pathways, and empirical confidence bounds.",
        "lang": "en"
    },
    {
        "id": "scene6_caregiver",
        "text": "When a high-criticality dose like Warfarin is missed, our real-time Server-Sent Event stream instantly triggers an escalation alert directly to the caregiver's dashboard, closing the safety loop.",
        "lang": "en"
    },
    {
        "id": "scene7_audit_ledger",
        "text": "Every dose confirmation and safety check is cryptographically recorded in an immutable 21 CFR Part 11-aligned SHA-256 hash-chained ledger, guaranteeing hospital-grade auditability and tamper detection.",
        "lang": "en"
    },
    {
        "id": "scene8_commercialization",
        "text": "With zero expensive hardware, sub-fifty paisa unit economics, and full compatibility with existing pharmaceutical packaging lines, SAFE CAP PLUS is ready for nationwide deployment across hospitals, pharmacies, and public health centers. Built for CIIA 6 National Innovation Exhibition.",
        "lang": "en"
    }
]

for s in scenes:
    out_path = os.path.join(OUT_DIR, f"{s['id']}.mp3")
    print(f"Generating {s['id']} ({s['lang']})...")
    tts = gTTS(text=s["text"], lang=s["lang"], slow=False)
    tts.save(out_path)
    print(f"Saved: {out_path}")

print("All voiceover segments generated successfully!")
