// =====================================================================
// PulseGuard test 2 - i2c_scanner
// Goal: find the I2C address of every chip on SDA=GPIO21 / SCL=GPIO22.
// Wire ONE module at a time first (3.3V, GND, SDA, SCL), then all three.
// Serial Monitor: 115200 baud.
// Expected with all three modules connected:
//   Found device at 0x3C  -> SSD1306 OLED (0x3D on some boards)
//   Found device at 0x57  -> MAX30102
//   Found device at 0x68  -> MPU6050 (0x69 if AD0 is HIGH)
//   3 device(s) found.
// If "0 device(s)": check 3.3V/GND, swapped SDA/SCL, loose breadboard rows,
// and the MAX30102 pull-up voltage (docs/wiring_guide.md).
// UNTESTED ON REAL HARDWARE.
// =====================================================================
#include <Wire.h>

const int SDA_PIN = 21;
const int SCL_PIN = 22;

const char* guessName(uint8_t a) {
  switch (a) {
    case 0x3C: case 0x3D: return "SSD1306 OLED";
    case 0x57: return "MAX30102";
    case 0x68: case 0x69: return "MPU6050";
    default: return "unknown";
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Wire.begin(SDA_PIN, SCL_PIN, 100000);   // 100 kHz: slow and forgiving for a first test
  Serial.println("\nPulseGuard i2c_scanner");
}

void loop() {
  int found = 0;
  Serial.println("Scanning 0x01..0x7E ...");
  for (uint8_t addr = 1; addr < 0x7F; addr++) {
    Wire.beginTransmission(addr);
    uint8_t err = Wire.endTransmission();
    if (err == 0) {
      Serial.printf("  Found device at 0x%02X  -> %s\n", addr, guessName(addr));
      found++;
    }
  }
  Serial.printf("%d device(s) found.\n\n", found);
  delay(3000);
}
