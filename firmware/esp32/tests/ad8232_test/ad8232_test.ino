// =====================================================================
// PulseGuard test 5 - ad8232_test
// !!! ECG SAFETY: while pads are on a person, the ESP32 must be powered
// !!! ONLY from the power bank. NO USB cable to a laptop or charger.
// This test therefore shows the ECG on the OLED, so it works without USB.
//  Part A (USB connected, NO person, pads not attached):
//     Serial Monitor 115200 shows "[rate] ~220 Hz, leads OFF" (see comment in loop).
//  Part B (UNPLUG USB first, power from the power bank, then attach pads):
//     the OLED draws the ECG trace. Expect one sharp spike (R-wave) about
//     every 0.5-1.2 s when the person sits still. "LEADS OFF" if a pad is loose.
// Wiring: AD8232 3.3V->3.3V, GND->GND, OUTPUT->GPIO34, LO+->GPIO32, LO-->GPIO33,
//         SDN not connected. OLED on SDA 21 / SCL 22 (from test 6).
// Pads (typical 3-lead placement): RA = right upper chest/right wrist,
//         LA = left upper chest/left wrist, RL = right lower abdomen/right ankle.
// Libraries: U8g2 2.37.1   UNTESTED ON REAL HARDWARE.
// =====================================================================
#include <Wire.h>
#include <U8g2lib.h>

U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
const int ECG_PIN = 34, LO_PLUS = 32, LO_MINUS = 33;
const uint32_t PERIOD_US = 4000;     // 250 Hz
uint32_t nextUs, count = 0, lastRate = 0;
uint8_t trace[128];                  // one OLED column per 4 samples
uint8_t col = 0;
int minV = 4095, maxV = 0, acc = 0, accN = 0;
float lastRateHz = 0;
bool leadsOff = true;

void setup() {
  Serial.begin(115200);
  delay(500);
  analogReadResolution(12);
  analogSetPinAttenuation(ECG_PIN, ADC_11db);
  pinMode(LO_PLUS, INPUT);
  pinMode(LO_MINUS, INPUT);
  Wire.begin(21, 22, 400000);
  oled.setI2CAddress(0x3C * 2);
  oled.setBusClock(400000);
  oled.begin();
  memset(trace, 40, sizeof(trace));
  nextUs = micros();
  lastRate = millis();
  Serial.println("\nPulseGuard ad8232_test (watch the OLED when on the power bank)");
}

void drawScreen() {
  oled.clearBuffer();
  oled.setFont(u8g2_font_5x7_tr);
  char buf[32];
  snprintf(buf, sizeof(buf), "ECG %.0f Hz  %s", lastRateHz, leadsOff ? "LEADS OFF" : "leads OK");
  oled.drawStr(0, 7, buf);
  for (int x = 1; x < 128; x++) oled.drawLine(x - 1, trace[(col + x - 1) % 128], x, trace[(col + x) % 128]);
  oled.sendBuffer();   // OK in a test. The main firmware sends in small strips instead.
}

void loop() {
  if ((int32_t)(micros() - nextUs) < 0) return;   // wait for the next 4 ms tick
  // If drawing the OLED made us late, skip the missed ticks instead of
  // taking them in a fast burst. So this test shows ~220 Hz, not 250 Hz.
  // (The main firmware samples in its own task, so it really gets 250 Hz.)
  if ((int32_t)(micros() - nextUs) > (int32_t)PERIOD_US) nextUs = micros();
  nextUs += PERIOD_US;
  bool loP = digitalRead(LO_PLUS), loM = digitalRead(LO_MINUS);
  leadsOff = loP || loM;
  int v = analogRead(ECG_PIN);
  count++;
  acc += v; accN++;
  if (v < minV) minV = v;
  if (v > maxV) maxV = v;
  if (accN == 4) {                                 // 4 samples -> 1 pixel column (62.5 columns/s)
    int span = max(maxV - minV, 200);
    int avg = acc / 4;
    trace[col] = 63 - (uint8_t)constrain((avg - minV) * 52 / span, 0, 52);
    col = (col + 1) % 128;
    acc = 0; accN = 0;
  }
  if (count % 50 == 0) drawScreen();               // ~5 screen updates per second
  if (millis() - lastRate >= 2000) {
    lastRateHz = count * 1000.0f / (millis() - lastRate);
    Serial.printf("[rate] %.1f Hz, leads %s (LO+=%d LO-=%d), last value %d\n", lastRateHz, leadsOff ? "OFF" : "OK", loP, loM, v);
    count = 0;
    lastRate = millis();
    minV = 4095; maxV = 0;                         // re-scale every 2 s
  }
}
