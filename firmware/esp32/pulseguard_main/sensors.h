// PulseGuard - sensors.h  (UNTESTED ON REAL HARDWARE)
#pragma once
#include <Arduino.h>

bool i2cDevicePresent(uint8_t addr);   // true if a chip answers at this address
bool mpuInit();                        // MPU6050 with Wire.h registers only
bool maxInit();                        // MAX30102 with the SparkFun library
void ecgInit();                        // ADC + leads-off pins
void startSamplingTasks();             // starts the ECG task and the I2C sensor task
