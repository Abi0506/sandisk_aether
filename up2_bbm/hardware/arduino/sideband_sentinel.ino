/*
 * PRISM-FW Sideband Sentinel — Arduino Nano Firmware
 * 
 * SSD Internal Management Controller receiving PRISM-FW predictions
 * over serial JSON and exposing them via I2C to an ESP32 bridge.
 * 
 * Fits within Nano limits: 32KB flash, 2KB SRAM.
 * 
 * Libraries: Wire.h (built-in), ArduinoJson v6 (Library Manager)
 */

#include <Wire.h>
#include <ArduinoJson.h>

#define ALERT_PIN 2
#define VCAP_PIN  A2
#define VCAP_CRIT 409   // 2.0V with 100k/47k divider, 5V Vref
#define I2C_ADDR  0x6A

// 20-byte packed OOB packet (matches Python pack_oob format)
typedef struct __attribute__((packed)) {
  uint8_t  pkt_type;     // 0x01=status, 0x02=alert, 0x03=last_gasp
  uint8_t  seq;
  uint16_t block_id;
  uint8_t  risk;         // 0-255 (R * 255)
  uint8_t  tier;         // AMPE tier 0-4
  uint8_t  phase;        // Weibull phase 0-2
  uint16_t pe;           // P/E cycle count
  uint8_t  top_sig;      // Top contributing signal ID 0-9
  uint8_t  sig_wt;       // Signal weight 0-255
  uint16_t ctf;          // Cycles to failure
  uint8_t  ldpc_rate;    // LDPC rate code 0-4
  uint8_t  temp;         // Temperature °C
  uint8_t  ber;          // BER * 1e7 clamped 0-255
  uint16_t ci_width;     // CI width * 65535
  uint16_t crc;          // CRC-16/CCITT
} OOBPacket;

volatile OOBPacket pkt = {
  0x01, 0, 0, 0, 0, 0, 0, 0, 0, 0xFFFF, 0, 40, 0, 0, 0
};

// CRC-16/CCITT: init=0xFFFF, poly=0x1021
uint16_t crc16(const uint8_t* d, uint8_t n) {
  uint16_t crc = 0xFFFF;
  for (uint8_t i = 0; i < n; i++) {
    crc ^= ((uint16_t)d[i]) << 8;
    for (uint8_t j = 0; j < 8; j++) {
      if (crc & 0x8000)
        crc = (crc << 1) ^ 0x1021;
      else
        crc = crc << 1;
    }
  }
  return crc;
}

void updateCRC() {
  pkt.crc = crc16((uint8_t*)&pkt, 18);
}

// I2C request handler — sends full 20-byte packet
void requestEvent() {
  Wire.write((uint8_t*)&pkt, sizeof(OOBPacket));
}

void setup() {
  Serial.begin(115200);
  pinMode(ALERT_PIN, OUTPUT);
  digitalWrite(ALERT_PIN, HIGH);  // Active-low alert

  Wire.begin(I2C_ADDR);
  Wire.onRequest(requestEvent);

  updateCRC();
  Serial.println(F("[SENTINEL] Ready. I2C=0x6A"));
}

void loop() {
  // --- Serial JSON Parsing ---
  if (Serial.available() > 0) {
    StaticJsonDocument<200> doc;
    DeserializationError err = deserializeJson(doc, Serial);

    if (!err) {
      pkt.pkt_type  = doc["t"]    | 0x01;
      pkt.seq++;
      pkt.block_id  = doc["bid"]  | (uint16_t)0;
      pkt.risk      = doc["r"]    | (uint8_t)0;
      pkt.tier      = doc["tier"] | (uint8_t)0;
      pkt.phase     = doc["ph"]   | (uint8_t)0;
      pkt.pe        = doc["pe"]   | (uint16_t)0;
      pkt.top_sig   = doc["ts"]   | (uint8_t)0;
      pkt.ctf       = doc["ctf"]  | (uint16_t)0xFFFF;
      pkt.ldpc_rate = doc["lr"]   | (uint8_t)0;
      pkt.temp      = doc["tmp"]  | (uint8_t)40;
      updateCRC();

      // High-risk alert: pull ALERT_PIN low for 10ms
      if (pkt.risk > 200) {
        digitalWrite(ALERT_PIN, LOW);
        delay(10);
        digitalWrite(ALERT_PIN, HIGH);
      }
    }
  }

  // --- Supercap Last-Gasp Simulation ---
  if (analogRead(VCAP_PIN) < VCAP_CRIT) {
    pkt.pkt_type = 0x03;  // Last gasp
    pkt.tier = 4;         // RETIREMENT
    updateCRC();

    // Short pulse for last-gasp indication
    digitalWrite(ALERT_PIN, LOW);
    delayMicroseconds(500);
    digitalWrite(ALERT_PIN, HIGH);
  }
}
