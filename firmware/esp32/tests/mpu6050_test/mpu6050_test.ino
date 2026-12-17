// =====================================================================
// PulseGuard test 4 - mpu6050_test   (Wire.h ONLY, no MPU6050 library)
// Wiring: VCC->3.3V, GND->GND, SDA->GPIO21, SCL->GPIO22, INT->GPIO23,
//         AD0 -> leave unconnected or GND (address 0x68).
// Serial Monitor 115200 baud. Expected when the board lies flat and still:
//   WHO_AM_I = 0x68
//   ax= 0.00 ay= 0.00 az= 1.00 g | gx= 0.0 gy= 0.0 gz= 0.0 dps | INT pin toggles: yes
// (az is about +1 g because of gravity; small offsets like 0.03 g or
// 2 dps are normal). Shake it: the numbers should change a lot.
// UNTESTED ON REAL HARDWARE.
// =====================================================================
#include <Wire.h>

const uint8_t MPU_ADDR = 0x68;    // change to 0x69 if the scanner found 0x69
const int INT_PIN = 23;
const float ACC_LSB_PER_G = 8192.0;   // +-4 g range
const float GYRO_LSB_PER_DPS = 65.5;  // +-500 deg/s range

void writeReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(val);
  Wire.endTransmission();
}

bool readRegs(uint8_t reg, uint8_t* buf, uint8_t len) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(MPU_ADDR, (size_t)len) != len) return false;
  for (uint8_t i = 0; i < len; i++) buf[i] = Wire.read();
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Wire.begin(21, 22, 400000);
  pinMode(INT_PIN, INPUT);
  Serial.println("\nPulseGuard mpu6050_test (Wire.h only)");
  uint8_t who = 0;
  if (!readRegs(0x75, &who, 1)) {
    Serial.println("No answer at 0x68. Check wiring / try 0x69.");
    while (true) delay(1000);
  }
  Serial.printf("WHO_AM_I = 0x%02X %s\n", who, who == 0x68 ? "(genuine MPU6050)" : "(not 0x68: clone chip, usually still works)");
  writeReg(0x6B, 0x00);   // wake up (it starts in sleep mode)
  delay(50);
  writeReg(0x1A, 0x03);   // digital low-pass filter ~44 Hz
  writeReg(0x19, 9);      // 100 samples/s inside the chip
  writeReg(0x1B, 0x08);   // gyro +-500 dps
  writeReg(0x1C, 0x08);   // accel +-4 g
  writeReg(0x38, 0x01);   // INT pin pulses when new data is ready
}

void loop() {
  // Count how many times the INT pin changed in 200 ms (should be > 0)
  int changes = 0, last = digitalRead(INT_PIN);
  uint32_t t0 = millis();
  while (millis() - t0 < 200) { int v = digitalRead(INT_PIN); if (v != last) { changes++; last = v; } }

  uint8_t b[14];
  if (!readRegs(0x3B, b, 14)) { Serial.println("read failed"); delay(500); return; }
  int16_t ax = (b[0] << 8) | b[1], ay = (b[2] << 8) | b[3], az = (b[4] << 8) | b[5];
  int16_t tr = (b[6] << 8) | b[7];
  int16_t gx = (b[8] << 8) | b[9], gy = (b[10] << 8) | b[11], gz = (b[12] << 8) | b[13];
  float tempC = tr / 340.0f + 36.53f;   // formula from the MPU-6000/6050 register map
  Serial.printf("ax=%5.2f ay=%5.2f az=%5.2f g | gx=%6.1f gy=%6.1f gz=%6.1f dps | T=%.1f C | INT pin toggles: %s\n",
                ax / ACC_LSB_PER_G, ay / ACC_LSB_PER_G, az / ACC_LSB_PER_G,
                gx / GYRO_LSB_PER_DPS, gy / GYRO_LSB_PER_DPS, gz / GYRO_LSB_PER_DPS, tempC,
                changes > 0 ? "yes" : "NO (check INT wire)");
  delay(300);
}
