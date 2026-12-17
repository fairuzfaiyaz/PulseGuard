// =====================================================================
// PulseGuard test 1 - blink_test
// Goal: prove the ESP32 board, USB cable, driver and upload all work.
// Wiring: NOTHING except the USB cable. Uses the on-board blue LED (GPIO 2
// on most DevKit V1 boards; if yours does not blink, your board has no
// LED on GPIO 2, which is fine: watch the Serial Monitor instead).
// Serial Monitor: 115200 baud.
// Expected output (one line per second):
//   PulseGuard blink_test: LED ON  (uptime 1 s)
//   PulseGuard blink_test: LED OFF (uptime 2 s)
// UNTESTED ON REAL HARDWARE.
// =====================================================================
const int ONBOARD_LED = 2;   // GPIO 2 is used only in this test

void setup() {
  Serial.begin(115200);
  delay(500);
  pinMode(ONBOARD_LED, OUTPUT);
  Serial.println();
  Serial.println("PulseGuard blink_test started");
  Serial.printf("Chip model: %s, revision %d, cores %d\n", ESP.getChipModel(), ESP.getChipRevision(), ESP.getChipCores());
  Serial.printf("Flash size: %lu bytes, free heap: %lu bytes\n", (unsigned long)ESP.getFlashChipSize(), (unsigned long)ESP.getFreeHeap());
}

void loop() {
  static bool on = false;
  on = !on;
  digitalWrite(ONBOARD_LED, on ? HIGH : LOW);
  Serial.printf("PulseGuard blink_test: LED %s (uptime %lu s)\n", on ? "ON " : "OFF", (unsigned long)(millis() / 1000));
  delay(1000);
}
