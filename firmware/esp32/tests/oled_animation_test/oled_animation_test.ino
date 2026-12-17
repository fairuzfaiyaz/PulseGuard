// =====================================================================
// PulseGuard test 6 - oled_animation_test
// Goal: check the SSD1306 OLED and preview the animations. It also
// MEASURES how long the I2C transfer takes, which explains why the main
// firmware sends the screen in 8 small strips.
// Wiring: OLED VCC->3.3V, GND->GND, SDA->GPIO21, SCL->GPIO22.
// Library: U8g2 by oliver 2.37.1
// Serial Monitor 115200. Expected (numbers are examples, yours will differ):
//   OLED found at 0x3C
//   full frame sendBuffer(): 24 ms | one strip updateDisplayArea(): 3 ms
// The screen cycles every 3 s: check mark, shaking hand, moving finger,
// spinning arrow, beating heart, progress bar.
// UNTESTED ON REAL HARDWARE.
// =====================================================================
#include <Wire.h>
#include <U8g2lib.h>

U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
const uint8_t OLED_ADDR = 0x3C;   // change to 0x3D if the scanner says so

void heart(int cx, int cy, int r) {
  oled.drawDisc(cx - r, cy, r);
  oled.drawDisc(cx + r, cy, r);
  oled.drawTriangle(cx - 2 * r - 1, cy + 1, cx + 2 * r + 1, cy + 1, cx, cy + 2 * r + 2);
}

void drawDemo(int which, uint32_t t) {
  oled.setFont(u8g2_font_helvB10_tr);
  switch (which) {
    case 0: {   // check mark drawn stroke by stroke
      float p = min(1.0f, (t % 1500) / 900.0f);
      int a = (int)(min(1.0f, p * 2) * 10), b = (int)(max(0.0f, p * 2 - 1) * 20);
      for (int k = 0; k < 3; k++) { oled.drawLine(10, 35 + k, 10 + a, 35 + k + a); if (b) oled.drawLine(20, 45 + k, 20 + b, 45 + k - b * 3 / 2); }
      oled.drawStr(46, 38, "ACCEPT");
      break; }
    case 1: {   // shaking hand
      int dx = (int)(3 * sinf(t / 60.0f));
      oled.drawRBox(12 + dx, 30, 14, 14, 2);
      for (int f = 0; f < 4; f++) oled.drawRBox(13 + dx + f * 3, 21, 3, 10, 1);
      oled.drawStr(46, 38, "KEEP STILL");
      break; }
    case 2: {   // finger moving onto the sensor
      oled.drawFrame(6, 50, 30, 6);
      oled.drawRBox(15, 22 + (int)((t % 1200) / 100), 12, 14, 4);
      oled.drawStr(46, 38, "REPOSITION");
      break; }
    case 3: {   // spinning arc
      float s = (t % 1000) / 1000.0f * 2 * PI;
      for (int i = 0; i < 28; i++) { float a = s + i * (1.5f * PI / 28); oled.drawDisc(21 + (int)(11 * cosf(a)), 37 + (int)(11 * sinf(a)), 1); }
      oled.drawStr(46, 38, "REPEAT");
      break; }
    case 4: {   // heart beating at 72 bpm
      float ph = fmodf((float)t, 833.0f) / 833.0f;
      heart(20, 30, ph < 0.12f ? 6 : 4);
      oled.drawStr(46, 38, "72 BPM");
      break; }
    default: {  // progress bar
      int w = (int)((t % 3000) / 3000.0f * 116);
      oled.drawRFrame(4, 30, 120, 10, 3);
      oled.drawRBox(6, 32, w, 6, 1);
      oled.drawStr(30, 58, "Measuring");
      break; }
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Wire.begin(21, 22, 400000);
  Wire.beginTransmission(OLED_ADDR);
  if (Wire.endTransmission() != 0) { Serial.println("OLED NOT found. Check wiring / address."); while (true) delay(1000); }
  Serial.printf("OLED found at 0x%02X\n", OLED_ADDR);
  oled.setI2CAddress(OLED_ADDR * 2);
  oled.setBusClock(400000);
  oled.begin();
}

void loop() {
  static uint32_t start = millis(), lastReport = 0;
  uint32_t t = millis() - start;
  oled.clearBuffer();
  drawDemo((t / 3000) % 6, t);
  if (millis() - lastReport > 3000) {   // measure both ways of sending, every 3 s
    lastReport = millis();
    uint32_t a = micros(); oled.sendBuffer(); uint32_t full = micros() - a;
    a = micros(); oled.updateDisplayArea(0, 0, 16, 1); uint32_t strip = micros() - a;
    Serial.printf("full frame sendBuffer(): %lu ms | one strip updateDisplayArea(): %lu ms\n",
                  (unsigned long)(full / 1000), (unsigned long)(strip / 1000));
  } else {
    for (uint8_t row = 0; row < 8; row++) oled.updateDisplayArea(0, row, 16, 1);
  }
  delay(30);
}
