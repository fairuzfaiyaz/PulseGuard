// =====================================================================
// PulseGuard test 7 - leds_switches_test
// Wiring (each LED with its OWN resistor, long leg = + to the GPIO side):
//   GPIO25 -> resistor -> green LED -> GND   (ACCEPT_READING)
//   GPIO26 -> resistor -> blue  LED -> GND   (KEEP_STILL)
//   GPIO27 -> resistor -> red   LED -> GND   (REPOSITION_SENSOR)
//   GPIO13 -> resistor -> red   LED -> GND   (REPEAT_MEASUREMENT)
//   Switch 1: GPIO18 <-> GND     Switch 2: GPIO19 <-> GND  (no resistor:
//   INPUT_PULLUP uses the ESP32's internal pull-up)
// Serial Monitor 115200. Expected:
//   LED chase: green, blue, red(27), red(13) light one after another.
//   Pressing Switch 1 prints "Switch 1 PRESSED" and lights all LEDs.
//   Pressing Switch 2 prints "Switch 2 PRESSED" and turns them off.
// If a switch prints PRESSED without touching it, it is wired to 3.3V
// instead of GND, or its legs are rotated on the breadboard.
// UNTESTED ON REAL HARDWARE.
// =====================================================================
const int LEDS[4] = {25, 26, 27, 13};
const char* NAMES[4] = {"green ACCEPT (25)", "blue KEEP_STILL (26)", "red REPOSITION (27)", "red REPEAT (13)"};
const int SW1 = 18, SW2 = 19;
bool allOn = false;

void setup() {
  Serial.begin(115200);
  delay(500);
  for (int i = 0; i < 4; i++) pinMode(LEDS[i], OUTPUT);
  pinMode(SW1, INPUT_PULLUP);
  pinMode(SW2, INPUT_PULLUP);
  Serial.println("\nPulseGuard leds_switches_test");
  for (int i = 0; i < 4; i++) {
    Serial.printf("LED %s ON\n", NAMES[i]);
    digitalWrite(LEDS[i], HIGH);
    delay(700);
    digitalWrite(LEDS[i], LOW);
  }
  Serial.println("Now press the switches.");
}

void loop() {
  static int last1 = HIGH, last2 = HIGH;
  int s1 = digitalRead(SW1), s2 = digitalRead(SW2);
  if (s1 == LOW && last1 == HIGH) { Serial.println("Switch 1 PRESSED"); allOn = true; }
  if (s2 == LOW && last2 == HIGH) { Serial.println("Switch 2 PRESSED"); allOn = false; }
  last1 = s1; last2 = s2;
  for (int i = 0; i < 4; i++) digitalWrite(LEDS[i], allOn ? HIGH : LOW);
  delay(30);   // simple debounce
}
