# SmartMedBox Hardware Wiring & Bill of Materials (BOM)

| Component | Qty | Purpose | Approx Cost (INR) |
|---|---|---|---|
| ESP32 DevKit V1 (BLE 5.0 + Wi-Fi) | 1 | Main microcontroller & Bluetooth GATT server | ₹450 |
| 1 kg Strain Gauge Load Cell + HX711 ADC | 1–4 | Measures tablet weight in each cell (±0.05 g) | ₹220 / channel |
| Active Piezo Buzzer (5V) | 1 | Audible medication reminder alarm | ₹30 |
| 5mm High-Brightness LEDs + 220Ω Resistors | 4 | Illuminates the scheduled medicine cell | ₹20 |
| 3.7V 18650 Li-Po + TP4056 Charger | 1 | Portable backup power | ₹280 |
| 3D-Printed 4-Cell Enclosure | 1 | Dedicated compartments with transparent lid | ₹500 |

## Pin Mapping (Cell 1)
- **HX711 DOUT** → `GPIO 16`
- **HX711 SCK** → `GPIO 4`
- **Buzzer (+)** → `GPIO 18`
- **Cell-1 LED (+)** → `GPIO 19`
- **VCC / GND** → `3.3V / GND`
