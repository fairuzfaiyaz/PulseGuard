// =====================================================================
// PulseGuard - main ESP32 firmware
// ---------------------------------------------------------------------
// Educational student prototype. NOT a medical device.
// UNTESTED ON REAL HARDWARE: it was written for the parts listed below,
// but nobody has run it on your boards yet. Do the tests in
// firmware/esp32/tests first (see START_TO_END_GUIDE.md).
//
// Board   : ESP32 DevKit V1 (ESP32-WROOM-32) -> Tools > Board > "ESP32 Dev Module"
// Core    : "esp32 by Espressif Systems" 3.3.13 (Boards Manager)
// Libraries (Library Manager):
//   U8g2 by oliver  2.37.1
//   SparkFun MAX3010x Pulse and Proximity Sensor Library 1.1.2
//   ArduinoJson by Benoit Blanchon 7.4.3
// MPU6050: NO library, only Wire.h registers.
//
// What this program does (no machine learning on the ESP32):
//  1. Samples ECG 250 Hz, PPG 100 Hz, motion 50 Hz into 4-second windows.
//  2. Sends each window as JSON to the laptop (HTTP POST /predict).
//  3. Shows the laptop's answer as an animation on the OLED and lights
//     the matching LED. Old answers are never shown as current.
//  4. If Wi-Fi or the laptop is down it keeps sampling, buffers a few
//     windows, warns "PC OFFLINE" and sends the backlog later.
//
// ECG SAFETY: while ECG pads are on a person, power the ESP32 ONLY from
// the power bank. Never connect USB to a laptop or charger at the same time.
// =====================================================================
#include <Wire.h>
#include <WiFi.h>
#include "config.h"
#include "shared_state.h"
#include "sensors.h"
#include "pg_network.h"
#include "display.h"

// ---------------- global shared state (declared in shared_state.h) ----
SemaphoreHandle_t g_i2cMutex = nullptr;
portMUX_TYPE      g_windowMux = portMUX_INITIALIZER_UNLOCKED;
portMUX_TYPE      g_stateMux = portMUX_INITIALIZER_UNLOCKED;
QueueHandle_t     g_freeQueue = nullptr;
QueueHandle_t     g_readyQueue = nullptr;
SensorWindow*     g_active = nullptr;
volatile uint32_t g_windowsDropped = 0;
volatile uint32_t g_lastCompletedSeq = 0;
volatile uint8_t  g_pendingButtons = 0;
volatile NetState g_netState = NET_WIFI_CONNECTING;
volatile uint32_t g_lastRttMs = 0;
ServerReply       g_reply = {};
SensorStatus      g_sensors = {};
LocalChecks       g_local = {};
char              g_sessionId[17] = {0};

// ---------------- buttons (debounced in loop) --------------------------
struct Button { uint8_t pin; bool lastStable; bool lastRead; uint32_t changedMs; };
static Button btnStart = {PIN_BTN_START, true, true, 0};
static Button btnReset = {PIN_BTN_RESET, true, true, 0};

// Returns true once per press (HIGH -> LOW, because INPUT_PULLUP)
static bool pressed(Button& b) {
  bool r = digitalRead(b.pin);
  uint32_t now = millis();
  if (r != b.lastRead) { b.lastRead = r; b.changedMs = now; }
  if (now - b.changedMs > 30 && r != b.lastStable) {   // stable for 30 ms
    b.lastStable = r;
    if (r == LOW) return true;
  }
  return false;
}

// ---------------- LEDs mirror the CURRENT recommendation ---------------
static void setLeds(bool a, bool k, bool p, bool r) {
  digitalWrite(PIN_LED_ACCEPT, a);
  digitalWrite(PIN_LED_KEEP_STILL, k);
  digitalWrite(PIN_LED_REPOSITION, p);
  digitalWrite(PIN_LED_REPEAT, r);
}

static void updateLeds() {
  ServerReply r;
  portENTER_CRITICAL(&g_stateMux);
  r = g_reply;
  portEXIT_CRITICAL(&g_stateMux);
  bool fresh = r.valid && (g_netState == NET_ONLINE) &&
               (millis() - r.received_ms) < STALE_RESULT_MS &&
               (r.seq + 2 >= g_lastCompletedSeq);
  if (!fresh) { setLeds(false, false, false, false); return; }   // stale -> all off
  setLeds(strcmp(r.prediction, "ACCEPT_READING") == 0,
          strcmp(r.prediction, "KEEP_STILL") == 0,
          strcmp(r.prediction, "REPOSITION_SENSOR") == 0,
          strcmp(r.prediction, "REPEAT_MEASUREMENT") == 0);
}

// ---------------- setup ------------------------------------------------
void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println();
  Serial.println("=== PulseGuard " FW_VERSION " (UNTESTED ON REAL HARDWARE) ===");

  pinMode(PIN_LED_ACCEPT, OUTPUT);
  pinMode(PIN_LED_KEEP_STILL, OUTPUT);
  pinMode(PIN_LED_REPOSITION, OUTPUT);
  pinMode(PIN_LED_REPEAT, OUTPUT);
  pinMode(PIN_BTN_START, INPUT_PULLUP);
  pinMode(PIN_BTN_RESET, INPUT_PULLUP);
  pinMode(PIN_MPU_INT, INPUT);
  setLeds(true, true, true, true);    // LED test: all on for a moment
  delay(300);
  setLeds(false, false, false, false);

  // Random session id for this power-on (the laptop echoes it back)
  snprintf(g_sessionId, sizeof(g_sessionId), "%08lx%08lx", (unsigned long)esp_random(), (unsigned long)esp_random());
  Serial.printf("Session id: %s\n", g_sessionId);

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, I2C_CLOCK_HZ);
  g_i2cMutex = xSemaphoreCreateMutex();

  // ---- window buffers (heap, not static: easier for the linker) ----
  g_freeQueue = xQueueCreate(WINDOW_POOL_SIZE, sizeof(SensorWindow*));
  g_readyQueue = xQueueCreate(WINDOW_POOL_SIZE, sizeof(SensorWindow*));
  for (int i = 0; i < WINDOW_POOL_SIZE; i++) {
    SensorWindow* w = (SensorWindow*)calloc(1, sizeof(SensorWindow));
    if (w == nullptr) { Serial.printf("Only %d window buffers fit in RAM\n", i); break; }
    if (i == 0) { g_active = w; w->seq = 1; w->t0_ms = millis(); }
    else xQueueSend(g_freeQueue, &w, 0);
  }
  Serial.printf("Window size %u bytes, free heap now %lu bytes\n", (unsigned)sizeof(SensorWindow), (unsigned long)ESP.getFreeHeap());

  // ---- boot animation + sensor checks ----
  g_sensors.oled = displayInit();
  if (g_sensors.oled) displayBootAnimation();
  else Serial.println("[OLED] not found at 0x3C - continuing without display");

  const char* labels[] = {"OLED", "MAX30102", "MPU6050", "ECG pins", "Wi-Fi", "PC server"};
  CheckState st[6] = {g_sensors.oled ? CHECK_OK : CHECK_FAIL, CHECK_WAIT, CHECK_WAIT, CHECK_WAIT, CHECK_WAIT, CHECK_WAIT};
  if (g_sensors.oled) displayBootChecks(labels, st, 6, "Checking sensors...");

  g_sensors.max30102 = maxInit();
  st[1] = g_sensors.max30102 ? CHECK_OK : CHECK_FAIL;
  Serial.printf("[MAX30102] %s\n", g_sensors.max30102 ? "OK" : "NOT FOUND (check wiring / pull-up voltage)");
  g_sensors.mpu6050 = mpuInit();
  st[2] = g_sensors.mpu6050 ? CHECK_OK : CHECK_FAIL;
  Serial.printf("[MPU6050] %s\n", g_sensors.mpu6050 ? "OK" : "NOT FOUND (check address 0x68/0x69)");
  ecgInit();
  st[3] = CHECK_OK;   // the AD8232 cannot be "detected"; the pins are set up. Leads are checked live.
  if (g_sensors.oled) displayBootChecks(labels, st, 6, "Connecting to Wi-Fi...");

  bool wifiOk = wifiConnectBlocking(15000);
  st[4] = wifiOk ? CHECK_OK : CHECK_FAIL;
  if (g_sensors.oled) displayBootChecks(labels, st, 6, "Contacting PC...");

  bool pcOk = false;
  if (wifiOk) {
    uint32_t t0 = millis();
    while (!pcOk && millis() - t0 < 6000) {
      if (g_sensors.oled) displayConnecting("Connecting to PC", millis() - t0);
      pcOk = pcHealthCheck();
      if (!pcOk) delay(300);
    }
  }
  st[5] = pcOk ? CHECK_OK : CHECK_FAIL;
  g_netState = !wifiOk ? NET_WIFI_LOST : (pcOk ? NET_ONLINE : NET_PC_OFFLINE);
  Serial.printf("[PC] %s\n", pcOk ? "server answered /health" : "no answer - will keep trying");
  if (g_sensors.oled) { displayBootChecks(labels, st, 6, pcOk ? "All set" : "Continuing anyway..."); delay(1500); }

  // ---- start the tasks ----
  g_active->t0_ms = millis();   // the first window starts now
  startSamplingTasks();       // core 1, priorities 5 (ECG) and 4 (I2C sensors)
  startNetworkTask();         // core 0, priority 1
  if (g_sensors.oled) startDisplayTask();   // core 1, priority 2
  Serial.println("Running. Serial prints one line per window sent.");
}

// ---------------- loop: buttons, LEDs, debug ---------------------------
// loop() runs on core 1 at priority 1, below every other task.
void loop() {
  if (pressed(btnStart)) {
    g_pendingButtons |= 1;                  // tell the laptop in the next window
    if (strcmp(currentScreenName(), "RESULTS") == 0) displayNextResultPage();
    Serial.println("[BTN] Switch 1 (start/confirm/next)");
  }
  if (pressed(btnReset)) {
    g_pendingButtons |= 2;
    displayDismissResult();
    Serial.println("[BTN] Switch 2 (reset/cancel)");
  }
  updateLeds();

  static uint32_t lastDebug = 0;
  if (millis() - lastDebug > 5000) {
    lastDebug = millis();
    Serial.printf("[ECG] LO+=%d LO-=%d leadsOff=%.0f%% (1 = that pad is off)\n",
                  digitalRead(PIN_ECG_LO_PLUS), digitalRead(PIN_ECG_LO_MINUS), g_local.leads_off_frac * 100.0f);
    Serial.printf("[DBG] screen=%s heap=%lu minHeap=%lu dropped=%lu lastSeq=%lu rtt=%lu ms\n",
                  currentScreenName(), (unsigned long)ESP.getFreeHeap(), (unsigned long)ESP.getMinFreeHeap(),
                  (unsigned long)g_windowsDropped, (unsigned long)g_lastCompletedSeq, (unsigned long)g_lastRttMs);
  }
  delay(10);
}
