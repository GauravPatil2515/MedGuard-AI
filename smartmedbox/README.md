# SmartMedBox — QR-Verified Medication Compliance, Alarm & Weight-Sensing Pillbox

**Live App (GitHub Pages):** [https://gauravpatil2515.github.io/SmartMedBox/](https://gauravpatil2515.github.io/SmartMedBox/)  
**Printable Bottle & Cap QR Label:** [https://gauravpatil2515.github.io/SmartMedBox/printable-qr-label.html](https://gauravpatil2515.github.io/SmartMedBox/printable-qr-label.html)

---

## Core System Architecture (6-Step Flow)
1. **Dispense & QR Tagging:** 30 tablets of **Glimepiride 2 mg** (`Batch GLM-2026-412`, `Exp 2027-11-30`) tagged with a unique bottle/cap QR code.
2. **Instant QR Scan & Authenticity Verification:** Scanning verifies manufacturer authenticity, batch number, and expiry date, and links the pack to the patient profile.
3. **Cross-Platform Web/PWA App:** Works on mobile browsers and desktop without friction.
4. **Patient & Guardian Onboarding:** Supports Phone+OTP, Email, or Social Sign-In, with consent-based **Doctor Linking**.
5. **Drug Monograph & Smart Alarm System:** Displays composition, uses, side effects, warnings, storage instructions, and dosage guide with **Web Audio alarms**, **Snooze**, **Mark Taken**, and **Skip** controls.
6. **Bluetooth Smart Medicine Box (Weight Sensors):** Interactive **3D Smart Box view** + **HX711 Load Cell & ESP32 BLE telemetry** tracking remaining tablet count by weight (`6.00 g → 5.80 g` = `30 → 29` tablets) and logging doses automatically to caregivers and doctors.

## Run Locally
```bash
npm install
npm run dev
```

## Hardware Firmware
See `hardware/esp32_smart_medbox.ino` and `hardware/WIRING_AND_BOM.md` for the ESP32 + HX711 BLE load-cell firmware.
