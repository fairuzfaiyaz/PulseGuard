// =====================================================================
// PulseGuard - config.h
// All pin numbers, sampling rates and sizes in ONE place.
// UNTESTED ON REAL HARDWARE. Check every pin against your own boards
// (docs/wiring_guide.md) before you power anything.
// Written for: Arduino IDE 2.x + "esp32 by Espressif Systems" core 3.3.13
// =====================================================================
#pragma once

// ---------------- Pins (ESP32 DevKit V1, ESP32-WROOM-32) -------------
#define PIN_I2C_SDA        21   // shared I2C data  (OLED, MAX30102, MPU6050)
#define PIN_I2C_SCL        22   // shared I2C clock
#define PIN_MPU_INT        23   // MPU6050 INT (data-ready). Wired, read only by the test sketch
#define PIN_ECG_OUT        34   // AD8232 OUTPUT -> ADC1 channel 6 (input-only pin)
#define PIN_ECG_LO_PLUS    32   // AD8232 LO+  (HIGH = a pad is off)
#define PIN_ECG_LO_MINUS   33   // AD8232 LO-  (HIGH = a pad is off)
#define PIN_LED_ACCEPT     25   // green LED  = ACCEPT_READING
#define PIN_LED_KEEP_STILL 26   // blue LED   = KEEP_STILL
#define PIN_LED_REPOSITION 27   // red LED    = REPOSITION_SENSOR
#define PIN_LED_REPEAT     13   // red LED    = REPEAT_MEASUREMENT
#define PIN_BTN_START      18   // Switch 1 = Start / confirm / next page (to GND, INPUT_PULLUP)
#define PIN_BTN_RESET      19   // Switch 2 = Reset / cancel             (to GND, INPUT_PULLUP)

// ---------------- I2C ------------------------------------------------
#define I2C_CLOCK_HZ       400000UL  // "fast mode". All three chips support 400 kHz
#define ADDR_OLED          0x3C      // some OLEDs use 0x3D - check with the I2C scanner
#define ADDR_MPU6050       0x68      // 0x69 if the AD0 pin is HIGH
#define ADDR_MAX30102      0x57      // fixed address

// ---------------- Sampling -------------------------------------------
// ECG 250 Hz: R-peaks are sharp, 4 ms timing steps are fine for heart
//             rate and simple HRV (RMSSD/SDNN).
// PPG 100 Hz: the pulse wave is slow (< 4 Hz); the MAX30102 samples at
//             400 Hz and averages 4 samples -> 100 Hz, timed by its OWN clock.
// IMU 50 Hz : hand movements are slower than ~20 Hz.
#define WINDOW_SECONDS     4
#define ECG_FS_HZ          250
#define PPG_FS_HZ          100
#define IMU_FS_HZ          50
#define ECG_PERIOD_MS      (1000 / ECG_FS_HZ)       // 4 ms
#define IMU_PERIOD_MS      (1000 / IMU_FS_HZ)       // 20 ms (also when the PPG FIFO is emptied)
#define ECG_PER_WINDOW     (ECG_FS_HZ * WINDOW_SECONDS)        // 1000 samples = exactly 4 s
#define PPG_MAX_PER_WINDOW (PPG_FS_HZ * WINDOW_SECONDS + 40)   // ~400 expected, room for clock drift
#define IMU_MAX_PER_WINDOW (IMU_FS_HZ * WINDOW_SECONDS + 20)   // ~200 expected

// MPU6050 full-scale ranges (sent to the laptop so it can convert to g and deg/s)
#define MPU_ACCEL_CONFIG   0x08      // +-4 g
#define MPU_ACCEL_LSB_PER_G 8192.0f
#define MPU_GYRO_CONFIG    0x08      // +-500 deg/s
#define MPU_GYRO_LSB_PER_DPS 65.5f

// ---------------- Buffers / network ----------------------------------
// Each window is ~9.6 KB. 6 windows = ~58 KB of RAM. One is being filled,
// one is being sent, up to 4 wait in the "offline" queue (16 s of data).
// If the laptop is offline longer than that, the OLDEST window is dropped.
#define WINDOW_POOL_SIZE   6
#define JSON_BUFFER_SIZE   36000     // one window as JSON is ~24 KB
#define HTTP_CONNECT_TIMEOUT_MS 2000
#define HTTP_TIMEOUT_MS    3000
#define STALE_RESULT_MS    10000     // a reply older than this is "stale" and NOT shown as current
#define PC_RETRY_MS        1500

// ---------------- Basic local checks (NOT machine learning) ----------
#define FINGER_IR_THRESHOLD 50000UL  // IR DC level below this = no finger (tune from the max30102_test)
// ECG "leads off" (the AD8232 LO+ / LO- pins). Made tolerant: short blips are ignored,
// and ECG pads are NOT needed for the PPG finger reading.
#define ECG_USE_LO_PINS        1      // 0 = ignore LO+/LO- completely (use if the LO wires are unreliable)
#define LEADS_OFF_FRACTION     0.8f   // more than 80% of the last second with a pad off ...
#define LEADS_OFF_HOLD_MS      3000   // ... for 3 s in a row before it counts as "leads off"
#define ECG_WARNING_FULLSCREEN 0      // 0 = only a small "NO ECG" tag; 1 = big warning screen

#define FW_VERSION "0.1.0-untested"
