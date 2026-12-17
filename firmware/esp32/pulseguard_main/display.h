// PulseGuard - display.h  (UNTESTED ON REAL HARDWARE)
#pragma once
#include <Arduino.h>

enum CheckState : uint8_t { CHECK_WAIT, CHECK_OK, CHECK_FAIL };

bool displayInit();                                   // false if no OLED answers
void displayBootAnimation();                          // ~2.5 s logo animation (blocking, only at boot)
void displayBootChecks(const char* labels[], const CheckState states[], uint8_t n, const char* footer);
void displayConnecting(const char* what, uint32_t elapsedMs);  // "Connecting to PC" animation frame
void displayNextResultPage();                         // Switch 1 on the result screen
void displayDismissResult();                          // Switch 2 on the result screen
void startDisplayTask();                              // non-blocking animations from now on
const char* currentScreenName();                      // for Serial debug
