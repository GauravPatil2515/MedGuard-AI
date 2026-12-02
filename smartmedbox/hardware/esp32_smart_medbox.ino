/*
 * SmartMedBox — ESP32 + HX711 Load Cell + BLE GATT + Alarm Buzzer Firmware
 * Hardware Prototype for CIIA-6 Exhibition (Glimepiride 2mg Demo)
 */

#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>
#include "HX711.h"

#define LOADCELL_DOUT_PIN  16
#define LOADCELL_SCK_PIN   4
#define BUZZER_PIN         18
#define CELL1_LED_PIN      19

#define SERVICE_UUID        "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
#define CHARACTERISTIC_UUID "beb5483e-36e1-4688-b7f5-ea07361b26a8"

HX711 scale;
BLECharacteristic *pCharacteristic;
bool deviceConnected = false;

// Calibration for 200mg (0.20g) Glimepiride 2mg tablets
float calibration_factor = 420.0; // Calibrate with known 10g test weight
const float TABLET_WEIGHT_G = 0.20;
int lastTabletCount = 30;

class MyServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer* pServer) { deviceConnected = true; }
  void onDisconnect(BLEServer* pServer) {
    deviceConnected = false;
    BLEDevice::startAdvertising();
  }
};

void setup() {
  Serial.begin(115200);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(CELL1_LED_PIN, OUTPUT);

  scale.begin(LOADCELL_DOUT_PIN, LOADCELL_SCK_PIN);
  scale.set_scale(calibration_factor);
  scale.tare(); // Zero out empty Cell-1 tray

  BLEDevice::init("SmartMedBox-ESP32");
  BLEServer *pServer = BLEDevice::createServer();
  pServer->setCallbacks(new MyServerCallbacks());

  BLEService *pService = pServer->createService(SERVICE_UUID);
  pCharacteristic = pService->createCharacteristic(
    CHARACTERISTIC_UUID,
    BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY
  );
  pCharacteristic->addDescriptor(new BLE2902());
  pService->start();
  BLEDevice::startAdvertising();

  Serial.println("SmartMedBox BLE Ready — Place 30 Glimepiride tablets in Cell-1.");
}

void loop() {
  float weightGrams = scale.get_units(5);
  if (weightGrams < 0) weightGrams = 0.0;

  int currentCount = round(weightGrams / TABLET_WEIGHT_G);

  if (currentCount != lastTabletCount) {
    lastTabletCount = currentCount;
    digitalWrite(CELL1_LED_PIN, HIGH);
    tone(BUZZER_PIN, 1200, 120);

    if (deviceConnected) {
      String payload = "{\"cell\":\"CELL-1\",\"weight_g\":" + String(weightGrams, 2) +
                       ",\"tablets\":" + String(currentCount) + "}";
      pCharacteristic->setValue(payload.c_str());
      pCharacteristic->notify();
      Serial.println("BLE Notify -> " + payload);
    }
    delay(300);
    digitalWrite(CELL1_LED_PIN, LOW);
  }
  delay(250);
}
