// =====================================================================
// PulseGuard - secrets.example.h
// 1. Copy this file and name the copy  secrets.h  (same folder).
// 2. Put your real Wi-Fi name, password and laptop IP in secrets.h.
// 3. secrets.h is listed in .gitignore, so it is never uploaded to GitHub.
// =====================================================================
#pragma once

#define WIFI_SSID      "YourWiFiName"
#define WIFI_PASSWORD  "YourWiFiPassword"

// Your laptop's IPv4 address on the SAME Wi-Fi (PowerShell: ipconfig).
// Example: "192.168.0.105". Do NOT write "localhost" here: for the ESP32,
// localhost would mean the ESP32 itself.
#define SERVER_HOST    "192.168.0.105"
#define SERVER_PORT    5000
