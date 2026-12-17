// PulseGuard - pg_network.h  (UNTESTED ON REAL HARDWARE)
#pragma once
#include <Arduino.h>

bool wifiConnectBlocking(uint32_t timeoutMs);   // used once at boot (shows progress on the OLED)
bool pcHealthCheck();                          // GET /health -> true if the laptop server answers
void startNetworkTask();                       // sends windows, receives replies (runs on core 0)
