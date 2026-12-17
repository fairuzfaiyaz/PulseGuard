// =====================================================================
// PulseGuard - communication_test  (step 5 of the guide)
// Goal: prove the ESP32 <-> laptop link with a SMALL test message before
// sending real sensor windows. The laptop answers with status "TEST".
// Needs: the Flask server running (python app.py) and secrets.h filled in.
// Serial Monitor 115200. Expected every 2 seconds:
//   POST /predict seq=1 -> HTTP 200 in 35 ms
//   reply: {"session_id":"commtest","seq":1,"status":"TEST","prediction":"TEST_ONLY",...}
//   seq check: OK
// UNTESTED ON REAL HARDWARE.
// =====================================================================
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include "secrets.h"

uint32_t seq = 0;

void setup() {
  Serial.begin(115200);
  delay(500);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("\nConnecting");
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.printf("\nESP32 IP %s\n", WiFi.localIP().toString().c_str());
}

void loop() {
  seq++;
  // A tiny window with fake numbers, clearly marked as a test.
  String body = "{\"test\":true,\"session_id\":\"commtest\",\"seq\":" + String(seq) +
                ",\"note\":\"communication_test - not sensor data\"}";
  HTTPClient http;
  http.setConnectTimeout(2000);
  http.setTimeout(3000);
  String url = String("http://") + SERVER_HOST + ":" + String(SERVER_PORT) + "/predict";
  uint32_t t0 = millis();
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(body);
  uint32_t rtt = millis() - t0;
  Serial.printf("POST /predict seq=%lu -> HTTP %d in %lu ms\n", (unsigned long)seq, code, (unsigned long)rtt);
  if (code == 200) {
    String reply = http.getString();
    Serial.println("reply: " + reply);
    JsonDocument doc;
    if (!deserializeJson(doc, reply)) {
      uint32_t rs = doc["seq"] | 0;
      Serial.printf("seq check: %s\n", rs == seq ? "OK" : "MISMATCH (stale reply would be ignored)");
    }
  } else {
    Serial.println("No reply: is app.py running? Correct IP? Firewall rule for port 5000?");
  }
  http.end();
  delay(2000);
}
