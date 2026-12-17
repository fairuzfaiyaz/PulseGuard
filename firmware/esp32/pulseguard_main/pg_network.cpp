// =====================================================================
// PulseGuard - pg_network.cpp
// Sends each finished window to the laptop as JSON (HTTP POST /predict)
// and stores the reply. Runs on core 0, next to the Wi-Fi driver, so the
// slow network calls (up to a few seconds) never delay the sampling tasks.
// UNTESTED ON REAL HARDWARE.
// =====================================================================
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include "pg_network.h"
#include "shared_state.h"
#include "secrets.h"     // create it from secrets.example.h

static char* jsonBuf = nullptr;   // one big buffer, allocated once
static size_t jsonLen = 0;

// --------------------- tiny JSON writer (no extra RAM) ---------------
// ArduinoJson would need ~60 KB to BUILD a 3000-number document, so we
// write the outgoing JSON by hand and use ArduinoJson only to READ the
// small reply.
static bool jsonAppend(const char* fmt, ...) {
  if (jsonLen >= JSON_BUFFER_SIZE) return false;
  va_list args;
  va_start(args, fmt);
  int n = vsnprintf(jsonBuf + jsonLen, JSON_BUFFER_SIZE - jsonLen, fmt, args);
  va_end(args);
  if (n < 0 || (size_t)n >= JSON_BUFFER_SIZE - jsonLen) { jsonLen = JSON_BUFFER_SIZE; return false; }
  jsonLen += n;
  return true;
}

static bool buildWindowJson(const SensorWindow* w) {
  jsonLen = 0;
  bool ok = true;
  ok &= jsonAppend("{\"device\":\"pulseguard-esp32\",\"fw\":\"%s\",\"session_id\":\"%s\",", FW_VERSION, g_sessionId);
  ok &= jsonAppend("\"seq\":%lu,\"t0_ms\":%lu,\"t_end_ms\":%lu,\"sent_ms\":%lu,\"buffered\":%s,",
                   (unsigned long)w->seq, (unsigned long)w->t0_ms, (unsigned long)w->t_end_ms,
                   (unsigned long)millis(), w->buffered ? "true" : "false");
  ok &= jsonAppend("\"fs\":{\"ecg\":%d,\"ppg\":%d,\"imu\":%d},", ECG_FS_HZ, PPG_FS_HZ, IMU_FS_HZ);
  ok &= jsonAppend("\"imu_scale\":{\"acc_lsb_per_g\":%.1f,\"gyro_lsb_per_dps\":%.1f},",
                   MPU_ACCEL_LSB_PER_G, MPU_GYRO_LSB_PER_DPS);
  ok &= jsonAppend("\"sensors\":{\"max30102\":%s,\"mpu6050\":%s,\"oled\":%s},",
                   g_sensors.max30102 ? "true" : "false", g_sensors.mpu6050 ? "true" : "false",
                   g_sensors.oled ? "true" : "false");
  ok &= jsonAppend("\"status\":{\"heap\":%lu,\"min_heap\":%lu,\"rssi\":%d,\"dropped\":%lu,\"last_rtt_ms\":%lu,\"uptime_ms\":%lu,\"ppg_lost\":%u},",
                   (unsigned long)ESP.getFreeHeap(), (unsigned long)ESP.getMinFreeHeap(), (int)WiFi.RSSI(),
                   (unsigned long)g_windowsDropped, (unsigned long)g_lastRttMs, (unsigned long)millis(),
                   (unsigned)w->ppg_lost);
  ok &= jsonAppend("\"buttons\":{\"start\":%s,\"reset\":%s},",
                   (w->btn_events & 1) ? "true" : "false", (w->btn_events & 2) ? "true" : "false");

  ok &= jsonAppend("\"ecg\":[");
  for (uint16_t i = 0; i < w->n_ecg && ok; i++) ok &= jsonAppend(i ? ",%d" : "%d", w->ecg[i]);
  ok &= jsonAppend("],\"ecg_lo\":\"");                     // one digit per sample: 0 = pads OK
  for (uint16_t i = 0; i < w->n_ecg && ok; i++) ok &= jsonAppend("%u", (unsigned)w->lo[i]);
  ok &= jsonAppend("\",\"ppg_red\":[");
  for (uint16_t i = 0; i < w->n_ppg && ok; i++) ok &= jsonAppend(i ? ",%lu" : "%lu", (unsigned long)w->red[i]);
  ok &= jsonAppend("],\"ppg_ir\":[");
  for (uint16_t i = 0; i < w->n_ppg && ok; i++) ok &= jsonAppend(i ? ",%lu" : "%lu", (unsigned long)w->ir[i]);
  ok &= jsonAppend("],\"imu\":[");
  for (uint16_t i = 0; i < w->n_imu && ok; i++) {
    ok &= jsonAppend("%s[%d,%d,%d,%d,%d,%d]", i ? "," : "",
                     w->imu[i][0], w->imu[i][1], w->imu[i][2], w->imu[i][3], w->imu[i][4], w->imu[i][5]);
  }
  ok &= jsonAppend("],\"imu_t\":[");
  for (uint16_t i = 0; i < w->n_imu && ok; i++) ok &= jsonAppend(i ? ",%u" : "%u", (unsigned)w->imu_t[i]);
  ok &= jsonAppend("]}");
  return ok;
}

// --------------------- reply handling ---------------------------------
static void copyStr(char* dst, size_t n, const char* src) {
  strncpy(dst, src ? src : "", n - 1);
  dst[n - 1] = '\0';
}

// Returns true if the reply is valid AND belongs to the window we sent.
static bool parseReply(const String& body, uint32_t sentSeq) {
  JsonDocument doc;
  if (deserializeJson(doc, body)) return false;                 // not JSON
  const char* sid = doc["session_id"] | "";
  uint32_t seq = doc["seq"] | 0;
  if (strcmp(sid, g_sessionId) != 0 || seq != sentSeq) {
    Serial.printf("[NET] ignored reply: seq %lu (sent %lu)\n", (unsigned long)seq, (unsigned long)sentSeq);
    return false;                                               // stale or for another device
  }
  ServerReply r = {};
  r.valid = true;
  r.seq = seq;
  r.received_ms = millis();
  copyStr(r.status, sizeof(r.status), doc["status"] | "ERROR");
  copyStr(r.prediction, sizeof(r.prediction), doc["prediction"] | "");
  copyStr(r.source, sizeof(r.source), doc["source"] | "");
  copyStr(r.oled_msg, sizeof(r.oled_msg), doc["oled_msg"] | "");
  r.hr = doc["hr"].isNull() ? NAN : doc["hr"].as<float>();
  r.quality = doc["quality"] | -1;
  copyStr(r.phase, sizeof(r.phase), doc["phase"] | "LIVE");
  r.progress = doc["progress"] | 0;
  r.remaining_s = doc["remaining_s"] | 0;
  JsonVariant res = doc["result"];
  r.has_result = !res.isNull();
  if (r.has_result) {
    r.res_hr = res["hr"].isNull() ? NAN : res["hr"].as<float>();
    r.res_spo2 = res["spo2"].isNull() ? NAN : res["spo2"].as<float>();
    r.res_rmssd = res["rmssd"].isNull() ? NAN : res["rmssd"].as<float>();
    copyStr(r.res_rested, sizeof(r.res_rested), res["rested"] | "N/A");
    r.res_quality = res["quality"] | -1;
  }
  portENTER_CRITICAL(&g_stateMux);
  g_reply = r;
  portEXIT_CRITICAL(&g_stateMux);
  return true;
}

static String serverUrl(const char* path) {
  return String("http://") + SERVER_HOST + ":" + String(SERVER_PORT) + path;
}

bool pcHealthCheck() {
  if (WiFi.status() != WL_CONNECTED) return false;
  HTTPClient http;
  http.setConnectTimeout(HTTP_CONNECT_TIMEOUT_MS);
  http.setTimeout(HTTP_TIMEOUT_MS);
  if (!http.begin(serverUrl("/health"))) return false;
  int code = http.GET();
  http.end();
  return code == 200;
}

bool wifiConnectBlocking(uint32_t timeoutMs) {
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);          // lower and steadier latency
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < timeoutMs) delay(200);
  bool ok = WiFi.status() == WL_CONNECTED;
  if (ok) Serial.printf("[NET] Wi-Fi OK, ESP32 IP = %s, RSSI = %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
  else Serial.println("[NET] Wi-Fi NOT connected (check SSID/password, 2.4 GHz only)");
  return ok;
}

static void setNetState(NetState s) {
  if (g_netState != s) {
    g_netState = s;
    const char* names[] = {"WIFI_CONNECTING", "WIFI_LOST", "PC_OFFLINE", "ONLINE"};
    Serial.printf("[NET] state -> %s\n", names[s]);
  }
}

// --------------------- the network task --------------------------------
static void networkTask(void*) {
  SensorWindow* sending = nullptr;     // window we own until it is delivered
  uint32_t lastWifiTry = 0;
  for (;;) {
    if (WiFi.status() != WL_CONNECTED) {
      setNetState(NET_WIFI_LOST);
      if (millis() - lastWifiTry > 5000) {   // try to reconnect every 5 s
        lastWifiTry = millis();
        WiFi.reconnect();
      }
      vTaskDelay(pdMS_TO_TICKS(250));
      continue;
    }
    if (sending == nullptr) {
      if (xQueueReceive(g_readyQueue, &sending, pdMS_TO_TICKS(200)) != pdTRUE) {
        // nothing to send; if the PC was offline, ping it so the screen updates
        if (g_netState != NET_ONLINE) {
          setNetState(pcHealthCheck() ? NET_ONLINE : NET_PC_OFFLINE);
          vTaskDelay(pdMS_TO_TICKS(PC_RETRY_MS));
        }
        continue;
      }
      // more windows waiting behind this one = we are sending a backlog
      if (uxQueueMessagesWaiting(g_readyQueue) > 0) sending->buffered = true;
    }

    if (!buildWindowJson(sending)) {
      Serial.println("[NET] JSON buffer too small - window skipped");
      xQueueSend(g_freeQueue, &sending, 0);
      sending = nullptr;
      continue;
    }

    HTTPClient http;
    http.setConnectTimeout(HTTP_CONNECT_TIMEOUT_MS);
    http.setTimeout(HTTP_TIMEOUT_MS);
    uint32_t t0 = millis();
    int code = -1;
    String body;
    if (http.begin(serverUrl("/predict"))) {
      http.addHeader("Content-Type", "application/json");
      code = http.POST((uint8_t*)jsonBuf, jsonLen);
      if (code == 200) body = http.getString();
      http.end();
    }
    uint32_t rtt = millis() - t0;

    if (code == 200) {
      g_lastRttMs = rtt;
      setNetState(NET_ONLINE);
      parseReply(body, sending->seq);
      Serial.printf("[NET] seq %lu sent (%u bytes) rtt %lu ms\n", (unsigned long)sending->seq, (unsigned)jsonLen, (unsigned long)rtt);
      xQueueSend(g_freeQueue, &sending, 0);   // give the buffer back
      sending = nullptr;
    } else if (code >= 400 && code < 500) {
      // The server understood but rejected this window (bad data). Do not retry forever.
      Serial.printf("[NET] seq %lu rejected, HTTP %d\n", (unsigned long)sending->seq, code);
      xQueueSend(g_freeQueue, &sending, 0);
      sending = nullptr;
    } else {
      // Laptop offline or server error: keep the window and try again later.
      Serial.printf("[NET] POST failed (code %d) - laptop offline? keeping seq %lu\n", code, (unsigned long)sending->seq);
      setNetState(NET_PC_OFFLINE);
      sending->buffered = true;
      vTaskDelay(pdMS_TO_TICKS(PC_RETRY_MS));
    }
  }
}

void startNetworkTask() {
  jsonBuf = (char*)malloc(JSON_BUFFER_SIZE);
  if (jsonBuf == nullptr) {
    Serial.println("[NET] FATAL: no RAM for the JSON buffer. Reduce WINDOW_POOL_SIZE in config.h");
    return;
  }
  // Core 0 = the same core as the Wi-Fi driver. Low priority.
  xTaskCreatePinnedToCore(networkTask, "net", 8192, nullptr, 1, nullptr, 0);
}
