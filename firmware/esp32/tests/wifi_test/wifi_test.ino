// =====================================================================
// PulseGuard test 8 - wifi_test
// Goal: join your Wi-Fi (2.4 GHz only: the ESP32 cannot use 5 GHz) and
// check that the laptop can be reached.
// Before compiling: copy secrets.example.h to secrets.h and fill it in.
// Serial Monitor 115200. Expected:
//   Connecting to "YourWiFiName" ......
//   Connected! ESP32 IP: 192.168.0.123  RSSI: -55 dBm  (closer to 0 = stronger)
//   Laptop 192.168.0.105:5000 TCP port open: YES   (only when the Flask server runs)
// "TCP port open: NO" = server not running, wrong IP, or Windows Firewall
// blocks port 5000 (see START_TO_END_GUIDE.md, firewall rule).
// UNTESTED ON REAL HARDWARE.
// =====================================================================
#include <WiFi.h>
#include "secrets.h"

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.printf("\nConnecting to \"%s\" ", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  uint32_t t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 20000) { delay(500); Serial.print("."); }
  Serial.println();
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("FAILED. Check the name/password, use a 2.4 GHz network, move closer to the router.");
    return;
  }
  Serial.printf("Connected! ESP32 IP: %s  RSSI: %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
}

void loop() {
  if (WiFi.status() == WL_CONNECTED) {
    NetworkClient client;
    bool open = client.connect(SERVER_HOST, SERVER_PORT, 2000);
    client.stop();
    Serial.printf("Laptop %s:%d TCP port open: %s   RSSI: %d dBm\n", SERVER_HOST, SERVER_PORT, open ? "YES" : "NO", WiFi.RSSI());
  } else {
    Serial.println("Wi-Fi lost, reconnecting...");
    WiFi.reconnect();
  }
  delay(3000);
}
