// =====================================================================
// PulseGuard - display.cpp
// Animated 128x64 OLED screens using the U8g2 library.
// UNTESTED ON REAL HARDWARE.
//
// Why the OLED cannot disturb sampling:
//  * Each frame is drawn into a RAM buffer first (no I2C traffic).
//  * The buffer is then sent in 8 strips of 128 bytes (one "tile row"
//    each, ~3 ms at 400 kHz) with updateDisplayArea(). Between strips the
//    I2C mutex is released, so the sensor task never waits more than ~3 ms.
//    A full refresh in one go (~25 ms) would block the bus far longer.
//  * The ECG is sampled from the ADC, which does not use I2C at all.
//  * The display task has a LOWER priority than both sampling tasks.
// =====================================================================
#include <U8g2lib.h>
#include <Wire.h>
#include <math.h>
#include "display.h"
#include "sensors.h"
#include "shared_state.h"

static U8G2_SSD1306_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE);

enum Screen : uint8_t {
  SCR_SENSOR_ERROR, SCR_WIFI_LOST, SCR_PC_OFFLINE, SCR_CONNECTING, SCR_RESULTS, SCR_NO_FINGER,
  SCR_LEADS_OFF, SCR_STALE, SCR_HEALTH_WAIT, SCR_HEALTH_RUNNING, SCR_HEALTH_FAILED, SCR_LIVE, SCR_WAITING
};
static const char* SCREEN_NAMES[] = {"SENSOR_ERROR", "WIFI_LOST", "PC_OFFLINE", "CONNECTING", "RESULTS",
  "NO_FINGER", "LEADS_OFF", "STALE", "HEALTH_WAIT", "HEALTH_RUNNING", "HEALTH_FAILED", "LIVE", "WAITING"};
static volatile Screen currentScreen = SCR_CONNECTING;
static volatile uint8_t resultPage = 0;
static volatile uint32_t resultPageChangedMs = 0;
static volatile uint32_t dismissedResultSeq = 0;   // results the user closed with Switch 2
static bool ecgOff = false;        // true only after leads were off for LEADS_OFF_HOLD_MS
static uint32_t leadsOffSinceMs = 0;

const char* currentScreenName() { return SCREEN_NAMES[currentScreen]; }

// ----------------------------- sending ---------------------------------
static void sendFrame() {
  for (uint8_t row = 0; row < 8; row++) {          // 8 tile rows of 8 pixels
    if (xSemaphoreTake(g_i2cMutex, pdMS_TO_TICKS(50)) == pdTRUE) {
      u8g2.updateDisplayArea(0, row, 16, 1);       // 16 tiles wide = 128 px, 1 tile high
      xSemaphoreGive(g_i2cMutex);
    }
  }
}

// ----------------------------- drawing helpers -------------------------
static void centerText(int y, const char* s) {
  int w = u8g2.getStrWidth(s);
  u8g2.drawStr((128 - w) / 2, y, s);
}

static void drawHeart(int cx, int cy, int r) {     // two circles + a triangle
  u8g2.drawDisc(cx - r, cy, r);
  u8g2.drawDisc(cx + r, cy, r);
  u8g2.drawTriangle(cx - 2 * r - 1, cy + 1, cx + 2 * r + 1, cy + 1, cx, cy + 2 * r + 2);
}

// Heart that "beats" at the given rate (bpm). Uses 60 bpm if unknown.
static void drawBeatingHeart(int cx, int cy, float bpm, uint32_t now) {
  if (isnan(bpm) || bpm < 30 || bpm > 220) bpm = 60;
  float periodMs = 60000.0f / bpm;
  float phase = fmodf((float)now, periodMs) / periodMs;
  int r = (phase < 0.12f) ? 5 : (phase < 0.24f ? 4 : 3);   // quick "thump", then rest
  drawHeart(cx, cy, r);
}

static void drawCheckMark(int x, int y, int s, float progress) {  // progress 0..1 draws it stroke by stroke
  int x1 = x, y1 = y + s / 2, x2 = x + s / 3, y2 = y + s, x3 = x + s, y3 = y;
  float p1 = progress * 2.0f; if (p1 > 1) p1 = 1;
  float p2 = progress * 2.0f - 1.0f; if (p2 < 0) p2 = 0; if (p2 > 1) p2 = 1;
  for (int t = 0; t < 3; t++) {                    // 3 px thick
    u8g2.drawLine(x1, y1 + t, x1 + (int)((x2 - x1) * p1), y1 + t + (int)((y2 - y1) * p1));
    if (p2 > 0) u8g2.drawLine(x2, y2 + t, x2 + (int)((x3 - x2) * p2), y2 + t + (int)((y3 - y2) * p2));
  }
}

static void drawCross(int x, int y, int s) {
  u8g2.drawLine(x, y, x + s, y + s);
  u8g2.drawLine(x + 1, y, x + s + 1, y + s);
  u8g2.drawLine(x + s, y, x, y + s);
  u8g2.drawLine(x + s + 1, y, x + 1, y + s);
}

static void drawWarningTriangle(int cx, int y, bool filled) {
  if (filled) {
    u8g2.drawTriangle(cx, y, cx - 12, y + 21, cx + 12, y + 21);
    u8g2.setDrawColor(0);
    u8g2.drawBox(cx - 1, y + 7, 3, 8);
    u8g2.drawBox(cx - 1, y + 17, 3, 2);
    u8g2.setDrawColor(1);
  } else {
    u8g2.drawLine(cx, y, cx - 12, y + 21);
    u8g2.drawLine(cx, y, cx + 12, y + 21);
    u8g2.drawHLine(cx - 12, y + 21, 25);
    u8g2.drawBox(cx - 1, y + 7, 3, 8);
    u8g2.drawBox(cx - 1, y + 17, 3, 2);
  }
}

// Wi-Fi bars + PC icon in the top-right corner (shown on every screen)
static void drawStatusBar(const char* title, NetState net, const char* tag) {
  u8g2.setFont(u8g2_font_5x7_tr);
  u8g2.drawStr(0, 7, title);
  int x = 104;
  int bars = (net == NET_WIFI_LOST || net == NET_WIFI_CONNECTING) ? 0 : 3;
  for (int i = 0; i < 3; i++) {
    int h = 2 + i * 2;
    if (i < bars) u8g2.drawBox(x + i * 3, 7 - h, 2, h);
    else u8g2.drawFrame(x + i * 3, 7 - h, 2, h);
  }
  // PC: small monitor, filled when the laptop answers
  u8g2.drawFrame(115, 0, 10, 7);
  if (net == NET_ONLINE) u8g2.drawBox(116, 1, 8, 5);
  else { u8g2.drawLine(116, 1, 123, 5); }
  u8g2.drawHLine(118, 7, 4);
  if (tag && tag[0]) {
    int w = u8g2.getStrWidth(tag);
    u8g2.drawStr(102 - w - 2, 7, tag);
  }
  u8g2.drawHLine(0, 9, 128);
}

// ----------------------------- animated icons --------------------------
static void iconAccept(uint32_t now) {
  float p = (now % 1500) / 900.0f; if (p > 1) p = 1;
  drawCheckMark(8, 22, 22, p);
}

static void iconKeepStill(uint32_t now) {          // a hand shaking left-right
  int dx = (int)(3 * sinf(now / 60.0f));
  int x = 12 + dx, y = 30;
  u8g2.drawRBox(x, y, 14, 14, 2);                  // palm
  for (int f = 0; f < 4; f++) u8g2.drawRBox(x + 1 + f * 3, y - 9 + (f == 0 || f == 3 ? 2 : 0), 3, 10, 1);
  u8g2.drawRBox(x + 13, y + 3, 7, 3, 1);           // thumb
  u8g2.drawLine(4, 28, 4, 40);                     // motion lines
  u8g2.drawLine(36, 28, 36, 40);
  if ((now / 150) % 2) { u8g2.drawLine(1, 31, 1, 37); u8g2.drawLine(39, 31, 39, 37); }
}

static void iconReposition(uint32_t now) {         // finger moving onto the sensor
  u8g2.drawFrame(6, 44, 30, 6);                    // sensor board
  u8g2.drawBox(18, 42, 6, 2);                      // sensor window
  int y = 18 + (int)((now % 1200) / 1200.0f * 12); // finger slides down
  u8g2.drawRBox(15, y, 12, 14, 4);
  u8g2.drawLine(38, 20, 38, 38);                   // arrow
  u8g2.drawTriangle(34, 34, 42, 34, 38, 41);
}

static void iconRepeat(uint32_t now) {             // spinning circular arrow
  int cx = 21, cy = 37, r = 11;
  float start = (now % 1000) / 1000.0f * 2 * PI;
  for (int i = 0; i < 28; i++) {                   // 270-degree arc
    float a = start + i * (1.5f * PI / 28);
    u8g2.drawDisc(cx + (int)(r * cosf(a)), cy + (int)(r * sinf(a)), 1);
  }
  float a = start + 1.5f * PI;                     // arrow head at the end of the arc
  int hx = cx + (int)(r * cosf(a)), hy = cy + (int)(r * sinf(a));
  float t = a + PI / 2;                            // tangent direction
  u8g2.drawTriangle(hx + (int)(5 * cosf(t)), hy + (int)(5 * sinf(t)),
                    hx + (int)(4 * cosf(a)), hy + (int)(4 * sinf(a)),
                    hx - (int)(4 * cosf(a)), hy - (int)(4 * sinf(a)));
}

// ----------------------------- screens ---------------------------------
static void screenWarning(const char* title, const char* l1, const char* l2, uint32_t now, NetState net) {
  drawStatusBar("PulseGuard", net, "");
  drawWarningTriangle(20, 18, (now / 400) % 2);
  u8g2.setFont(u8g2_font_helvB08_tr);
  u8g2.drawStr(40, 24, title);
  u8g2.setFont(u8g2_font_6x10_tf);
  u8g2.drawStr(40, 38, l1);
  u8g2.drawStr(40, 50, l2);
}

static void screenLive(const ServerReply& r, uint32_t now, NetState net) {
  const char* tag = "";
  if (strcmp(r.status, "TEST") == 0) tag = "TEST";
  else if (ecgOff) tag = "NO ECG";               // PPG still works without the pads
  else if (strcmp(r.source, "rule_baseline") == 0) tag = "RULE";
  drawStatusBar("Signal check", net, tag);

  const char* p = r.prediction;
  const char* l1 = r.oled_msg[0] ? r.oled_msg : p;
  const char* l2 = "";
  if (strcmp(p, "ACCEPT_READING") == 0)          { iconAccept(now);     l1 = "GOOD SIGNAL"; l2 = "Reading OK"; }
  else if (strcmp(p, "KEEP_STILL") == 0)         { iconKeepStill(now);  l1 = "KEEP STILL"; l2 = "Rest your hand"; }
  else if (strcmp(p, "REPOSITION_SENSOR") == 0)  { iconReposition(now); l1 = "REPOSITION"; l2 = r.oled_msg[0] ? r.oled_msg : "Fix the sensor"; }
  else if (strcmp(p, "REPEAT_MEASUREMENT") == 0) { iconRepeat(now);     l1 = "REPEAT"; l2 = "Measure again"; }

  u8g2.setFont(u8g2_font_helvB10_tr);
  u8g2.drawStr(46, 28, l1);
  u8g2.setFont(u8g2_font_6x10_tf);
  u8g2.drawStr(46, 41, l2);

  char buf[24];
  u8g2.drawHLine(0, 52, 128);
  if (!isnan(r.hr)) snprintf(buf, sizeof(buf), "HR %d", (int)lroundf(r.hr));
  else snprintf(buf, sizeof(buf), "HR --");
  u8g2.drawStr(16, 63, buf);
  drawBeatingHeart(6, 56, r.hr, now);
  if (r.quality >= 0) snprintf(buf, sizeof(buf), "Q %d%%", r.quality);
  else snprintf(buf, sizeof(buf), "Q --");
  u8g2.drawStr(84, 63, buf);
}

static void screenHealthWait(uint32_t now, NetState net) {
  drawStatusBar("Health check", net, "");
  u8g2.setFont(u8g2_font_helvB08_tr);
  centerText(24, "Sit still, sensors on");
  u8g2.setFont(u8g2_font_6x10_tf);
  centerText(37, "Press START (Switch 1)");
  int r = 6 + (int)(2 * sinf(now / 200.0f));       // pulsing button
  u8g2.drawCircle(64, 52, r);
  u8g2.drawDisc(64, 52, 3);
}

static void screenHealthRunning(const ServerReply& r, uint32_t now, NetState net) {
  drawStatusBar("Measuring...", net, "");
  drawBeatingHeart(14, 22, r.hr, now);
  u8g2.setFont(u8g2_font_logisoso22_tn);
  char buf[16];
  snprintf(buf, sizeof(buf), "%d", r.remaining_s);
  u8g2.drawStr(34, 38, buf);
  u8g2.setFont(u8g2_font_6x10_tf);
  u8g2.drawStr(80, 26, "seconds");
  u8g2.drawStr(80, 37, "left");
  u8g2.drawRFrame(4, 44, 120, 8, 3);               // progress bar
  int w = (int)(116 * constrain(r.progress, 0, 100) / 100.0f);
  if (w > 0) u8g2.drawRBox(6, 46, w, 4, 1);
  bool ok = strcmp(r.prediction, "ACCEPT_READING") == 0;
  centerText(63, ok ? "Stay relaxed" : (r.oled_msg[0] ? r.oled_msg : "Paused: fix signal"));
}

static void screenResults(const ServerReply& r, uint32_t now, NetState net) {
  char title[20];
  snprintf(title, sizeof(title), "Result %u/4", (unsigned)(resultPage + 1));
  drawStatusBar(title, net, "");
  char buf[24];
  switch (resultPage) {
    case 0:   // heart rate with a heart pulsing at the measured rate
      drawBeatingHeart(18, 26, r.res_hr, now);
      u8g2.setFont(u8g2_font_logisoso22_tn);
      if (!isnan(r.res_hr)) snprintf(buf, sizeof(buf), "%d", (int)lroundf(r.res_hr)); else snprintf(buf, sizeof(buf), "--");
      u8g2.drawStr(40, 40, buf);
      u8g2.setFont(u8g2_font_6x10_tf);
      u8g2.drawStr(92, 40, "BPM");
      centerText(58, "Resting heart rate");
      break;
    case 1:   // SpO2 (experimental)
      u8g2.setFont(u8g2_font_logisoso22_tn);
      if (!isnan(r.res_spo2)) snprintf(buf, sizeof(buf), "%d", (int)lroundf(r.res_spo2)); else snprintf(buf, sizeof(buf), "--");
      u8g2.drawStr(20, 40, buf);
      u8g2.setFont(u8g2_font_6x10_tf);
      u8g2.drawStr(64, 30, "% SpO2");
      u8g2.drawStr(64, 41, "(exp.)");
      centerText(58, "Uncalibrated estimate");
      break;
    case 2:   // HRV + resting state
      u8g2.setFont(u8g2_font_6x10_tf);
      if (!isnan(r.res_rmssd)) snprintf(buf, sizeof(buf), "RMSSD %d ms", (int)lroundf(r.res_rmssd)); else snprintf(buf, sizeof(buf), "RMSSD --");
      centerText(26, buf);
      u8g2.setFont(u8g2_font_helvB10_tr);
      centerText(46, strcmp(r.res_rested, "NOT_RESTED") == 0 ? "NOT RESTED" : (strcmp(r.res_rested, "RESTED") == 0 ? "RESTED" : "N/A"));
      u8g2.setFont(u8g2_font_5x7_tr);
      centerText(60, "Model 2 (resting state)");
      break;
    default:  // quality
      u8g2.setFont(u8g2_font_6x10_tf);
      centerText(24, "Reading quality");
      u8g2.drawRFrame(14, 32, 100, 10, 3);
      if (r.res_quality > 0) u8g2.drawRBox(16, 34, (int)(96 * constrain(r.res_quality, 0, 100) / 100.0f), 6, 1);
      snprintf(buf, sizeof(buf), "%d / 100", r.res_quality);
      centerText(56, buf);
      break;
  }
}

static void screenConnectingFrame(const char* what, uint32_t now) {
  u8g2.setFont(u8g2_font_helvB08_tr);
  centerText(16, what);
  for (int i = 0; i < 3; i++) {                    // Wi-Fi arcs appearing one by one
    if ((int)((now / 300) % 4) > i) u8g2.drawCircle(64, 52, 6 + i * 6, U8G2_DRAW_UPPER_LEFT | U8G2_DRAW_UPPER_RIGHT);
  }
  u8g2.drawDisc(64, 52, 2);
  u8g2.setFont(u8g2_font_5x7_tr);
  int dots = (now / 300) % 4;
  char buf[8] = "";
  for (int i = 0; i < dots; i++) strcat(buf, ".");
  centerText(63, buf);
}

// ----------------------------- choosing a screen ------------------------

static void updateEcgOff(const LocalChecks& lc, uint32_t now) {
  if (lc.leads_off_frac > LEADS_OFF_FRACTION) {
    if (leadsOffSinceMs == 0) leadsOffSinceMs = now ? now : 1;
    ecgOff = (now - leadsOffSinceMs) >= LEADS_OFF_HOLD_MS;
  } else {
    leadsOffSinceMs = 0;
    ecgOff = false;
  }
}

static Screen chooseScreen(const ServerReply& r, NetState net, const LocalChecks& lc, uint32_t now) {
  updateEcgOff(lc, now);
  if (!g_sensors.max30102 && !g_sensors.mpu6050) return SCR_SENSOR_ERROR;
  if (net == NET_WIFI_LOST || net == NET_WIFI_CONNECTING) return SCR_WIFI_LOST;
  if (net == NET_PC_OFFLINE) return SCR_PC_OFFLINE;
  if (!r.valid) return SCR_WAITING;
  bool fresh = (now - r.received_ms) < STALE_RESULT_MS && r.seq + 2 >= g_lastCompletedSeq;
  if (strcmp(r.phase, "HEALTH_DONE") == 0 && r.has_result && dismissedResultSeq == 0) return SCR_RESULTS;
  if (strcmp(r.phase, "HEALTH_DONE") != 0) dismissedResultSeq = 0;      // a new check can show results again
  if (!g_sensors.max30102) return SCR_SENSOR_ERROR;
  if (lc.ir_level < FINGER_IR_THRESHOLD) return SCR_NO_FINGER;
#if ECG_WARNING_FULLSCREEN
  if (ecgOff) return SCR_LEADS_OFF;
#endif
  if (!fresh) return SCR_STALE;
  if (strcmp(r.phase, "HEALTH_WAIT") == 0) return SCR_HEALTH_WAIT;
  if (strcmp(r.phase, "HEALTH_RUNNING") == 0) return SCR_HEALTH_RUNNING;
  if (strcmp(r.phase, "HEALTH_FAILED") == 0) return SCR_HEALTH_FAILED;
  return SCR_LIVE;
}

void displayNextResultPage() { resultPage = (resultPage + 1) % 4; resultPageChangedMs = millis(); }
void displayDismissResult()  { dismissedResultSeq = 1; resultPage = 0; }

static void displayTask(void*) {
  for (;;) {
    uint32_t now = millis();
    ServerReply r;
    LocalChecks lc;
    portENTER_CRITICAL(&g_stateMux);
    r = g_reply;
    lc = g_local;
    portEXIT_CRITICAL(&g_stateMux);
    NetState net = g_netState;

    Screen s = chooseScreen(r, net, lc, now);
    if (s == SCR_RESULTS && now - resultPageChangedMs > 4000) {   // auto-cycle the result pages
      resultPage = (resultPage + 1) % 4;
      resultPageChangedMs = now;
    }
    currentScreen = s;

    u8g2.clearBuffer();                                            // draw in RAM only
    switch (s) {
      case SCR_SENSOR_ERROR:  screenWarning("SENSOR ERROR", "Check wiring,", "run i2c_scanner", now, net); break;
      case SCR_WIFI_LOST:     screenWarning("WI-FI LOST", "Reconnecting...", "Data is buffered", now, net); break;
      case SCR_PC_OFFLINE:    screenWarning("PC OFFLINE", "Start the server", "Data is buffered", now, net); break;
      case SCR_NO_FINGER:     screenWarning("NO FINGER", "Place finger on", "the PPG sensor", now, net); break;
      case SCR_LEADS_OFF:     screenWarning("ECG LEADS OFF", "Check the 3", "electrode pads", now, net); break;
      case SCR_STALE:         screenWarning("STALE RESULT", "Waiting for a", "new reply...", now, net); break;
      case SCR_HEALTH_FAILED: screenWarning("CHECK FAILED", "Too many bad", "readings. Retry", now, net); break;
      case SCR_WAITING:       drawStatusBar("PulseGuard", net, ""); screenConnectingFrame("Waiting for 1st result", now); break;
      case SCR_CONNECTING:    screenConnectingFrame("Connecting to PC", now); break;
      case SCR_HEALTH_WAIT:   screenHealthWait(now, net); break;
      case SCR_HEALTH_RUNNING:screenHealthRunning(r, now, net); break;
      case SCR_RESULTS:       screenResults(r, now, net); break;
      case SCR_LIVE:          screenLive(r, now, net); break;
    }
    sendFrame();                                                   // 8 short I2C bursts
    vTaskDelay(pdMS_TO_TICKS(40));                                 // ~15 frames per second
  }
}

// ----------------------------- boot-time (blocking) ---------------------
bool displayInit() {
  if (!i2cDevicePresent(ADDR_OLED)) return false;
  u8g2.setI2CAddress(ADDR_OLED * 2);       // U8g2 wants the 8-bit form (0x3C -> 0x78)
  u8g2.setBusClock(I2C_CLOCK_HZ);
  u8g2.begin();
  return true;
}

void displayBootAnimation() {
  uint32_t start = millis();
  while (millis() - start < 2500) {
    uint32_t t = millis() - start;
    u8g2.clearBuffer();
    // ECG-like line drawn from left to right
    int upto = (int)(t / 1500.0f * 128); if (upto > 128) upto = 128;
    int prevY = 40;
    for (int x = 0; x < upto; x++) {
      int y = 40;
      int k = x % 42;
      if (k == 18) y = 30; else if (k == 20) y = 14; else if (k == 22) y = 50; else if (k == 24) y = 38;
      u8g2.drawLine(x == 0 ? 0 : x - 1, prevY, x, y);
      prevY = y;
    }
    if (t > 1200) {
      u8g2.setDrawColor(0); u8g2.drawBox(14, 44, 100, 18); u8g2.setDrawColor(1);
      u8g2.setFont(u8g2_font_helvB10_tr);
      centerText(58, "PulseGuard");
    }
    if (t > 1800) drawBeatingHeart(112, 22, 90, millis());
    u8g2.sendBuffer();
    delay(30);
  }
}

void displayBootChecks(const char* labels[], const CheckState states[], uint8_t n, const char* footer) {
  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_5x7_tr);
  u8g2.drawStr(0, 7, "Startup checks");
  u8g2.drawHLine(0, 9, 128);
  for (uint8_t i = 0; i < n; i++) {
    int col = i / 4, row = i % 4;
    int x = col * 64, y = 20 + row * 11;
    u8g2.drawStr(x + 12, y, labels[i]);
    if (states[i] == CHECK_OK) drawCheckMark(x + 1, y - 7, 7, 1.0f);
    else if (states[i] == CHECK_FAIL) drawCross(x + 1, y - 7, 6);
    else if ((millis() / 250) % 2) u8g2.drawFrame(x + 2, y - 6, 5, 5);
  }
  if (footer) { u8g2.drawStr(0, 63, footer); }
  u8g2.sendBuffer();
}

void displayConnecting(const char* what, uint32_t elapsedMs) {
  u8g2.clearBuffer();
  screenConnectingFrame(what, elapsedMs);
  u8g2.sendBuffer();
}

void startDisplayTask() {
  // Core 1, priority 2: lower than both sampling tasks (5 and 4).
  xTaskCreatePinnedToCore(displayTask, "display", 6144, nullptr, 2, nullptr, 1);
}
