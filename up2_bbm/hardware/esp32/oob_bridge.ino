/*
 * PRISM-FW OOB Bridge — ESP32 Firmware
 * 
 * Reads 20-byte OOB packets from Arduino Nano via I2C,
 * broadcasts them over BLE using Environmental Sensing service (0x181A).
 * 
 * BLE Characteristics:
 *   0xFF03 — Full 20-byte packet (NOTIFY + READ)
 *   0xFF01 — Risk byte only (NOTIFY)
 *   0xFF02 — High-risk alert (INDICATE)
 *   0xFF04 — Last-gasp notification (NOTIFY + READ)
 * 
 * Requires: Arduino ESP32 core (Board Manager)
 */

#include <Wire.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

#define SLAVE_ADDR 0x6A
#define ALERT_PIN  4
#define SDA_PIN    21
#define SCL_PIN    22
#define SMBUS_BMC_ADDR 0x48
#define SMBUS_ALERT_REG 0x10

BLECharacteristic *pFull     = nullptr;
BLECharacteristic *pRisk     = nullptr;
BLECharacteristic *pAlert    = nullptr;
BLECharacteristic *pLastGasp = nullptr;
BLEAdvertising    *pAdv      = nullptr;

volatile bool alertFlag = false;
uint8_t buf[20];

static const char* TIER_ABBR[] = {"NRM", "ELV", "MIG", "AGG", "RET"};

void send_smbus_alert(uint8_t block_id, uint8_t severity) {
  Wire.beginTransmission(SMBUS_BMC_ADDR);
  Wire.write(SMBUS_ALERT_REG);
  Wire.write(block_id);
  Wire.write(severity);
  Wire.write(0xAB);
  Wire.endTransmission();
  Serial.print("[SMBus] Alert sent: block=");
  Serial.print(block_id);
  Serial.print(" severity=");
  Serial.println(severity);
}

// ISR for ALERT_PIN falling edge from Arduino
void IRAM_ATTR onAlert() {
  alertFlag = true;
}

void fetchAndNotify() {
  Wire.requestFrom(SLAVE_ADDR, 20);
  int idx = 0;
  while (Wire.available() && idx < 20) {
    buf[idx++] = Wire.read();
  }
  if (idx < 20) return;  // incomplete read

  // Notify full packet
  if (pFull) {
    pFull->setValue(buf, 20);
    pFull->notify();
  }

  // Notify risk byte (buf[4])
  if (pRisk) {
    pRisk->setValue(&buf[4], 1);
    pRisk->notify();
  }

  // High-risk alert (tier >= 3: AGGRESSIVE or RETIREMENT)
  if (buf[5] >= 3 && pAlert) {
    pAlert->setValue(buf, 20);
    pAlert->indicate();
    send_smbus_alert(buf[3], buf[5]);
  }

  // Last-gasp notification (pkt_type == 0x03)
  if (buf[0] == 0x03 && pLastGasp) {
    pLastGasp->setValue(buf, 20);
    pLastGasp->notify();
  }

  // Update BLE advertising name with risk and tier
  uint8_t riskVal = buf[4];
  uint8_t tierVal = buf[5];
  if (tierVal > 4) tierVal = 4;

  char name[24];
  snprintf(name, sizeof(name), "PRISM-%d-%s", riskVal, TIER_ABBR[tierVal]);

  if (pAdv) {
    pAdv->stop();
    BLEDevice::deinit(false);
    BLEDevice::init(name);

    BLEServer *srv = BLEDevice::createServer();
    BLEService *svc = srv->createService(BLEUUID((uint16_t)0x181A));

    pFull = svc->createCharacteristic(
      BLEUUID((uint16_t)0xFF03),
      BLECharacteristic::PROPERTY_NOTIFY | BLECharacteristic::PROPERTY_READ
    );
    pFull->addDescriptor(new BLE2902());

    pRisk = svc->createCharacteristic(
      BLEUUID((uint16_t)0xFF01),
      BLECharacteristic::PROPERTY_NOTIFY
    );
    pRisk->addDescriptor(new BLE2902());

    pAlert = svc->createCharacteristic(
      BLEUUID((uint16_t)0xFF02),
      BLECharacteristic::PROPERTY_INDICATE
    );
    pAlert->addDescriptor(new BLE2902());

    pLastGasp = svc->createCharacteristic(
      BLEUUID((uint16_t)0xFF04),
      BLECharacteristic::PROPERTY_NOTIFY | BLECharacteristic::PROPERTY_READ
    );
    pLastGasp->addDescriptor(new BLE2902());

    svc->start();

    pAdv = BLEDevice::getAdvertising();
    pAdv->addServiceUUID(BLEUUID((uint16_t)0x181A));
    pAdv->start();
  }
}

void setup() {
  Serial.begin(115200);

  Wire.begin(SDA_PIN, SCL_PIN);
  pinMode(ALERT_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(ALERT_PIN), onAlert, FALLING);
  Serial.println("[OOB] SMBus/I2C initialized for BMC alerts");

  // Initialize BLE
  BLEDevice::init("PRISM-SSD-INIT");
  BLEServer *srv = BLEDevice::createServer();
  BLEService *svc = srv->createService(BLEUUID((uint16_t)0x181A));

  pFull = svc->createCharacteristic(
    BLEUUID((uint16_t)0xFF03),
    BLECharacteristic::PROPERTY_NOTIFY | BLECharacteristic::PROPERTY_READ
  );
  pFull->addDescriptor(new BLE2902());

  pRisk = svc->createCharacteristic(
    BLEUUID((uint16_t)0xFF01),
    BLECharacteristic::PROPERTY_NOTIFY
  );
  pRisk->addDescriptor(new BLE2902());

  pAlert = svc->createCharacteristic(
    BLEUUID((uint16_t)0xFF02),
    BLECharacteristic::PROPERTY_INDICATE
  );
  pAlert->addDescriptor(new BLE2902());

  pLastGasp = svc->createCharacteristic(
    BLEUUID((uint16_t)0xFF04),
    BLECharacteristic::PROPERTY_NOTIFY | BLECharacteristic::PROPERTY_READ
  );
  pLastGasp->addDescriptor(new BLE2902());

  svc->start();

  pAdv = BLEDevice::getAdvertising();
  pAdv->addServiceUUID(BLEUUID((uint16_t)0x181A));
  pAdv->start();

  Serial.println("[OOB-BRIDGE] BLE advertising as PRISM-SSD-INIT");
}

void loop() {
  // Alert interrupt triggered
  if (alertFlag) {
    alertFlag = false;
    fetchAndNotify();
  }

  // Periodic polling every 500ms
  static unsigned long last = 0;
  if (millis() - last > 500) {
    last = millis();
    fetchAndNotify();
  }
}
