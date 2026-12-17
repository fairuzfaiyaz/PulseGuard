// =====================================================================
// PulseGuard - sensors.cpp
// Reads the AD8232 (ECG), MAX30102 (PPG) and MPU6050 (motion) and fills
// 4-second windows. NO machine learning here.
// UNTESTED ON REAL HARDWARE.
//
// Why two sampling tasks?
//  * ecgTask (250 Hz) only uses the ADC, never the I2C bus, so it can
//    never be delayed by the OLED or by a slow I2C transfer.
//  * i2cSensorTask (every 20 ms) reads the MPU6050 and empties the
//    MAX30102 FIFO. The MAX30102 keeps time with its own clock and stores
//    up to 32 samples (320 ms), so a short wait for the bus loses nothing.
// =====================================================================
#include <Wire.h>
#include "MAX30105.h"          // SparkFun MAX3010x library (also works for MAX30102)
#include "sensors.h"
#include "shared_state.h"

static MAX30105 maxSensor;

// ------------------------- small I2C helpers --------------------------
bool i2cDevicePresent(uint8_t addr) {
  Wire.beginTransmission(addr);
  return Wire.endTransmission() == 0;   // 0 = the chip answered (ACK)
}

static bool i2cWriteReg(uint8_t addr, uint8_t reg, uint8_t value) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

static bool i2cReadRegs(uint8_t addr, uint8_t reg, uint8_t* buf, uint8_t len) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;   // false = repeated start
  if (Wire.requestFrom(addr, (size_t)len) != len) return false;
  for (uint8_t i = 0; i < len; i++) buf[i] = Wire.read();
  return true;
}

// ------------------------- MPU6050 (Wire.h only) ----------------------
bool mpuInit() {
  uint8_t who = 0;
  if (!i2cReadRegs(ADDR_MPU6050, 0x75, &who, 1)) return false;   // WHO_AM_I
  // A genuine MPU6050 answers 0x68. Some clone chips answer other values;
  // we accept them but print a warning.
  if (who != 0x68) Serial.printf("[MPU] WHO_AM_I = 0x%02X (expected 0x68, clone chip?)\n", who);

  bool ok = true;
  ok &= i2cWriteReg(ADDR_MPU6050, 0x6B, 0x00);            // PWR_MGMT_1: wake up
  delay(50);
  ok &= i2cWriteReg(ADDR_MPU6050, 0x1A, 0x03);            // CONFIG: low-pass filter ~44 Hz
  ok &= i2cWriteReg(ADDR_MPU6050, 0x19, 9);               // SMPLRT_DIV: 1 kHz / (1+9) = 100 Hz inside the chip
  ok &= i2cWriteReg(ADDR_MPU6050, 0x1B, MPU_GYRO_CONFIG); // +-500 deg/s
  ok &= i2cWriteReg(ADDR_MPU6050, 0x1C, MPU_ACCEL_CONFIG);// +-4 g
  ok &= i2cWriteReg(ADDR_MPU6050, 0x38, 0x01);            // INT_ENABLE: data-ready on the INT pin
  return ok;
}

// Reads accel X/Y/Z, temperature, gyro X/Y/Z: 14 bytes, big-endian.
static bool mpuRead(int16_t out[6]) {
  uint8_t b[14];
  if (!i2cReadRegs(ADDR_MPU6050, 0x3B, b, 14)) return false;
  out[0] = (int16_t)((b[0] << 8) | b[1]);    // accel X
  out[1] = (int16_t)((b[2] << 8) | b[3]);    // accel Y
  out[2] = (int16_t)((b[4] << 8) | b[5]);    // accel Z
  // b[6], b[7] = temperature (not used)
  out[3] = (int16_t)((b[8] << 8) | b[9]);    // gyro X
  out[4] = (int16_t)((b[10] << 8) | b[11]);  // gyro Y
  out[5] = (int16_t)((b[12] << 8) | b[13]);  // gyro Z
  return true;
}

// ------------------------- MAX30102 -----------------------------------
bool maxInit() {
  // begin() checks the part ID. It calls Wire.begin() again, which is
  // harmless on ESP32 (the bus is already started).
  if (!maxSensor.begin(Wire, I2C_SPEED_FAST)) return false;
  // powerLevel 0x1F (~6.4 mA), average 4, ledMode 2 (Red + IR),
  // 400 samples/s, pulse width 411 us, ADC range 4096
  // -> 400 / 4 = 100 samples per second reach the FIFO.
  maxSensor.setup(0x1F, 4, 2, 400, 411, 4096);
  maxSensor.clearFIFO();
  return true;
}

// We read the FIFO ourselves instead of using check()/getFIFOIR(): the
// library keeps only 4 samples in RAM, so samples would be overwritten if
// the bus was busy for more than ~30 ms. Reading directly keeps all of them.
static uint8_t maxReadFifo(uint32_t* red, uint32_t* ir, uint8_t maxSamples, bool* overflow) {
  uint8_t wr = maxSensor.getWritePointer();
  uint8_t rd = maxSensor.getReadPointer();
  uint8_t ovf = maxSensor.readRegister8(ADDR_MAX30102, 0x05);  // OVF_COUNTER
  *overflow = (ovf != 0);
  uint8_t n = (uint8_t)((wr - rd) & 0x1F);                     // samples waiting (0..31)
  if (n > maxSamples) n = maxSamples;
  uint8_t done = 0;
  while (done < n) {
    uint8_t chunk = n - done;
    if (chunk > 20) chunk = 20;                                // 20 x 6 bytes = 120 bytes < 128-byte Wire buffer
    Wire.beginTransmission(ADDR_MAX30102);
    Wire.write(0x07);                                          // FIFO_DATA register
    if (Wire.endTransmission(false) != 0) break;
    uint8_t bytes = chunk * 6;
    if (Wire.requestFrom((uint8_t)ADDR_MAX30102, (size_t)bytes) != bytes) break;
    for (uint8_t i = 0; i < chunk; i++) {
      uint32_t r = ((uint32_t)Wire.read() << 16) | ((uint32_t)Wire.read() << 8) | Wire.read();
      uint32_t x = ((uint32_t)Wire.read() << 16) | ((uint32_t)Wire.read() << 8) | Wire.read();
      red[done + i] = r & 0x3FFFF;                             // 18-bit values
      ir[done + i]  = x & 0x3FFFF;
    }
    done += chunk;
  }
  return done;
}

// ------------------------- AD8232 ECG ---------------------------------
void ecgInit() {
  analogReadResolution(12);                          // 0..4095
  analogSetPinAttenuation(PIN_ECG_OUT, ADC_11db);    // measure up to ~3.1 V
  // Pull-down: if a LO wire is loose, the pin reads "pads OK" instead of random "leads off".
  pinMode(PIN_ECG_LO_PLUS, INPUT_PULLDOWN);
  pinMode(PIN_ECG_LO_MINUS, INPUT_PULLDOWN);
}

// ------------------------- window hand-over ---------------------------
// Called by the ECG task when the window has 1000 ECG samples (exactly 4 s).
static void finishWindowAndStartNext(uint32_t nowMs) {
  SensorWindow* next = nullptr;
  if (xQueueReceive(g_freeQueue, &next, 0) != pdTRUE) {
    // No empty window left: the laptop has been offline too long.
    // Re-use the OLDEST waiting window (its data is lost).
    if (xQueueReceive(g_readyQueue, &next, 0) == pdTRUE) {
      g_windowsDropped = g_windowsDropped + 1;
    } else {
      // Should never happen; keep filling the same window from the start.
      next = nullptr;
    }
  }
  SensorWindow* done = nullptr;
  portENTER_CRITICAL(&g_windowMux);
  if (next != nullptr) {
    done = g_active;
    done->t_end_ms = nowMs;
    done->btn_events = g_pendingButtons;
    g_pendingButtons = 0;
    next->seq = done->seq + 1;
    next->t0_ms = nowMs;
    next->n_ecg = next->n_ppg = next->n_imu = 0;
    next->ppg_lost = 0;
    next->btn_events = 0;
    next->buffered = false;
    g_active = next;
  } else {
    g_active->n_ecg = g_active->n_ppg = g_active->n_imu = 0;
    g_active->t0_ms = nowMs;
  }
  portEXIT_CRITICAL(&g_windowMux);
  if (done != nullptr) {
    g_lastCompletedSeq = done->seq;
    xQueueSend(g_readyQueue, &done, 0);
  }
}

// ------------------------- ECG task (250 Hz) --------------------------
static void ecgTask(void*) {
  TickType_t lastWake = xTaskGetTickCount();
  uint16_t loRing = 0;          // how many of the last 250 samples were "leads off"
  uint8_t loHistory[ECG_FS_HZ] = {0};
  uint16_t loIdx = 0;
  for (;;) {
    vTaskDelayUntil(&lastWake, pdMS_TO_TICKS(ECG_PERIOD_MS));   // steady 4 ms rhythm
    int16_t v = (int16_t)analogRead(PIN_ECG_OUT);
#if ECG_USE_LO_PINS
    uint8_t lo = (digitalRead(PIN_ECG_LO_PLUS) ? 1 : 0) | (digitalRead(PIN_ECG_LO_MINUS) ? 2 : 0);
#else
    uint8_t lo = 0;                 // LO pins ignored (config.h)
#endif
    uint32_t now = millis();

    // running "leads off" fraction for the local warning screen
    uint8_t isOff = lo ? 1 : 0;
    loRing += isOff;
    loRing -= loHistory[loIdx];
    loHistory[loIdx] = isOff;
    loIdx = (loIdx + 1) % ECG_FS_HZ;

    bool full = false;
    portENTER_CRITICAL(&g_windowMux);
    SensorWindow* w = g_active;
    if (w->n_ecg < ECG_PER_WINDOW) {
      w->ecg[w->n_ecg] = v;
      w->lo[w->n_ecg] = lo;
      w->n_ecg++;
    }
    full = (w->n_ecg >= ECG_PER_WINDOW);
    portEXIT_CRITICAL(&g_windowMux);

    portENTER_CRITICAL(&g_stateMux);
    g_local.leads_off_frac = loRing / (float)ECG_FS_HZ;
    portEXIT_CRITICAL(&g_stateMux);

    if (full) finishWindowAndStartNext(now);
  }
}

// ------------------------- I2C sensor task (every 20 ms) --------------
static void i2cSensorTask(void*) {
  TickType_t lastWake = xTaskGetTickCount();
  uint32_t red[32], ir[32];
  for (;;) {
    vTaskDelayUntil(&lastWake, pdMS_TO_TICKS(IMU_PERIOD_MS));
    int16_t imu[6] = {0};
    bool imuOk = false;
    uint8_t nPpg = 0;
    bool ovf = false;
    uint32_t now = millis();

    // Take the bus. The OLED task only holds it for ~3 ms at a time.
    if (xSemaphoreTake(g_i2cMutex, pdMS_TO_TICKS(15)) == pdTRUE) {
      if (g_sensors.mpu6050) imuOk = mpuRead(imu);
      if (g_sensors.max30102) nPpg = maxReadFifo(red, ir, 32, &ovf);
      xSemaphoreGive(g_i2cMutex);
    }

    portENTER_CRITICAL(&g_windowMux);
    SensorWindow* w = g_active;
    if (imuOk && w->n_imu < IMU_MAX_PER_WINDOW) {
      for (int k = 0; k < 6; k++) w->imu[w->n_imu][k] = imu[k];
      w->imu_t[w->n_imu] = (uint16_t)(now - w->t0_ms);
      w->n_imu++;
    }
    for (uint8_t i = 0; i < nPpg; i++) {
      if (w->n_ppg < PPG_MAX_PER_WINDOW) {
        w->red[w->n_ppg] = red[i];
        w->ir[w->n_ppg] = ir[i];
        w->n_ppg++;
      } else {
        w->ppg_lost++;
      }
    }
    if (ovf) w->ppg_lost++;
    portEXIT_CRITICAL(&g_windowMux);

    if (nPpg > 0) {
      portENTER_CRITICAL(&g_stateMux);
      g_local.ir_level = ir[nPpg - 1];
      portEXIT_CRITICAL(&g_stateMux);
    }
  }
}

void startSamplingTasks() {
  // Core 1, high priority: sampling must never wait for Wi-Fi or the OLED.
  xTaskCreatePinnedToCore(ecgTask, "ecg", 4096, nullptr, 5, nullptr, 1);
  xTaskCreatePinnedToCore(i2cSensorTask, "i2cSensors", 4096, nullptr, 4, nullptr, 1);
}
