// =====================================================================
// PulseGuard test 3 - max30102_test
// Goal: check the MAX30102 answers, see raw IR/Red values, measure the
// real sample rate and find YOUR "finger present" IR threshold.
// Wiring: VIN->3.3V, GND->GND, SDA->GPIO21, SCL->GPIO22 (INT not used).
// Library: SparkFun MAX3010x Pulse and Proximity Sensor Library 1.1.2
// Serial Monitor 115200 baud. Expected:
//   MAX30102 found. Part ID OK.
//   no finger: IR ~ a few hundred to a few thousand
//   finger resting on the sensor: IR rises to tens of thousands or more
//   [rate] 100.0 samples/s   (should be close to 100)
// Tip: Tools > Serial Plotter shows the pulse wave (lines "ir:" and "red:").
// Write down IR with and without a finger -> set FINGER_IR_THRESHOLD in
// pulseguard_main/config.h halfway between them.
// UNTESTED ON REAL HARDWARE.
// =====================================================================
#include <Wire.h>
#include "MAX30105.h"

MAX30105 sensor;
uint32_t count = 0, lastRateMs = 0;
bool plotterMode = false;   // set to true to print only numbers for the Serial Plotter

void setup() {
  Serial.begin(115200);
  delay(500);
  Wire.begin(21, 22, 400000);
  Serial.println("\nPulseGuard max30102_test");
  if (!sensor.begin(Wire, I2C_SPEED_FAST)) {
    Serial.println("MAX30102 NOT found. Check wiring, run i2c_scanner, check the 1.8V pull-up issue in docs/wiring_guide.md");
    while (true) delay(1000);
  }
  Serial.println("MAX30102 found. Part ID OK.");
  sensor.setup(0x1F, 4, 2, 400, 411, 4096);   // same settings as the main firmware -> 100 samples/s
  sensor.clearFIFO();
  lastRateMs = millis();
}

void loop() {
  sensor.check();                       // read new samples from the chip
  while (sensor.available()) {          // (fine here: we call check() very often)
    uint32_t red = sensor.getFIFORed();
    uint32_t ir = sensor.getFIFOIR();
    sensor.nextSample();
    count++;
    if (plotterMode) Serial.printf("ir:%lu,red:%lu\n", (unsigned long)ir, (unsigned long)red);
    else if (count % 25 == 0) Serial.printf("IR=%6lu  RED=%6lu  %s\n", (unsigned long)ir, (unsigned long)red, ir > 50000 ? "(finger?)" : "(no finger?)");
  }
  if (millis() - lastRateMs >= 5000) {
    if (!plotterMode) Serial.printf("[rate] %.1f samples/s\n", count * 1000.0f / (millis() - lastRateMs));
    count = 0;
    lastRateMs = millis();
  }
}
