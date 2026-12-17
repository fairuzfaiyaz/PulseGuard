// =====================================================================
// PulseGuard - shared_state.h
// Data shared between the FreeRTOS tasks (sampling, network, display).
// UNTESTED ON REAL HARDWARE.
// =====================================================================
#pragma once
#include <Arduino.h>
#include "config.h"

// ---------- One 4-second window of raw sensor data -------------------
struct SensorWindow {
  uint32_t seq;            // window number since boot (1, 2, 3, ...)
  uint32_t t0_ms;          // millis() when the window started
  uint32_t t_end_ms;       // millis() when the window finished
  uint16_t n_ecg;          // ECG samples stored (1000 when complete)
  uint16_t n_ppg;          // PPG samples stored (~400)
  uint16_t n_imu;          // IMU samples stored (~200)
  uint16_t ppg_lost;       // PPG samples lost (FIFO overflow or buffer full)
  uint8_t  btn_events;     // bit0 = Switch 1 pressed, bit1 = Switch 2 pressed
  bool     buffered;       // true if this window waited in the offline queue
  int16_t  ecg[ECG_PER_WINDOW];          // raw 12-bit ADC values 0..4095
  uint8_t  lo[ECG_PER_WINDOW];           // bit0 = LO+ high, bit1 = LO- high
  uint32_t red[PPG_MAX_PER_WINDOW];      // MAX30102 red LED values (18-bit)
  uint32_t ir[PPG_MAX_PER_WINDOW];       // MAX30102 infrared values (18-bit)
  int16_t  imu[IMU_MAX_PER_WINDOW][6];   // ax, ay, az, gx, gy, gz (raw)
  uint16_t imu_t[IMU_MAX_PER_WINDOW];    // ms since t0_ms for each IMU sample
};

// ---------- Network / server state -----------------------------------
enum NetState : uint8_t { NET_WIFI_CONNECTING, NET_WIFI_LOST, NET_PC_OFFLINE, NET_ONLINE };

// The latest valid reply from the laptop (copied out under a lock).
struct ServerReply {
  bool     valid;              // false until the first good reply arrives
  uint32_t seq;                // which window this reply belongs to
  uint32_t received_ms;        // millis() when it arrived
  char     status[12];         // OK, TEST, NO_MODEL, ERROR
  char     prediction[24];     // ACCEPT_READING, KEEP_STILL, REPOSITION_SENSOR, REPEAT_MEASUREMENT
  char     source[16];         // model, rule, rule_baseline, test
  char     oled_msg[24];       // short text to show
  float    hr;                 // heart rate (bpm) or NAN if not valid
  int      quality;            // 0..100 or -1
  char     phase[16];          // LIVE, HEALTH_WAIT, HEALTH_RUNNING, HEALTH_DONE, HEALTH_FAILED
  int      progress;           // 0..100 during the health check
  int      remaining_s;        // seconds left in the health check
  // Final health-check results (phase == HEALTH_DONE)
  bool     has_result;
  float    res_hr;
  float    res_spo2;
  float    res_rmssd;
  char     res_rested[12];     // RESTED, NOT_RESTED, N/A
  int      res_quality;
};

// ---------- Sensor presence found at boot -----------------------------
struct SensorStatus {
  bool oled;
  bool max30102;
  bool mpu6050;
};

// ---------- Live values for local checks (no ML) ----------------------
struct LocalChecks {
  uint32_t ir_level;      // latest IR value (finger present if high)
  float    leads_off_frac;// fraction of last second with leads off
};

// ---------- Globals (defined in pulseguard_main.ino) -------------------
extern SemaphoreHandle_t g_i2cMutex;     // only ONE task may use the I2C bus at a time
extern portMUX_TYPE      g_windowMux;    // protects the active window pointer
extern portMUX_TYPE      g_stateMux;     // protects reply / net state / local checks
extern QueueHandle_t     g_freeQueue;    // empty windows ready to be filled
extern QueueHandle_t     g_readyQueue;   // finished windows waiting to be sent
extern SensorWindow*     g_active;       // the window being filled right now
extern volatile uint32_t g_windowsDropped;
extern volatile uint32_t g_lastCompletedSeq;
extern volatile uint8_t  g_pendingButtons;   // buttons pressed since last window
extern volatile NetState g_netState;
extern volatile uint32_t g_lastRttMs;
extern ServerReply       g_reply;
extern SensorStatus      g_sensors;
extern LocalChecks       g_local;
extern char              g_sessionId[17];
