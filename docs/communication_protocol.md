# Communication protocol (ESP32 <-> laptop)

Local Wi-Fi only, HTTP + JSON, no cloud. Server: Flask on the laptop, port 5000, listening on `0.0.0.0`.

## Endpoints

| Method | Path | Used by | Purpose |
|---|---|---|---|
| GET | `/health` | ESP32 (boot, and while offline) | `{"ok": true}` if the server runs |
| GET | `/status` | you / dashboard | Models loaded (with file size, synthetic flag), counters, device status |
| POST | `/predict` | ESP32 | One 4-second window in, one recommendation out |
| POST | `/predict` with `"test": true` | `communication_test` sketch | Clearly labelled TEST reply, no ML |
| GET | `/api/live?since=<seq>&sid=<session>` | dashboard | Latest result, new waveforms, device, health-check status |
| POST | `/api/health/form`, `/api/health/start`, `/api/health/cancel` | dashboard | Health-check flow |
| GET | `/api/health/status`, `/api/users`, `/api/history/<user>` | dashboard | Results and history |
| GET | `/api/report/<user>/<session>.pdf` | dashboard | PDF report |
| POST | `/api/record/start`, `/api/record/stop`; GET `/api/recordings` | dashboard | Labelled data collection |
| POST | `/api/replay/start`, `/api/replay/stop` | dashboard | REPLAY of your own recordings |
| GET | `/api/export/live_log.csv`, `/api/export/history/<user>.csv` | dashboard | CSV export |

## Window JSON (ESP32 -> laptop), about 24 KB

```json
{
  "device": "pulseguard-esp32", "fw": "0.1.0-untested",
  "session_id": "3fa2c91b7d0e4a11",
  "seq": 42, "t0_ms": 168004, "t_end_ms": 172004, "sent_ms": 172050, "buffered": false,
  "fs": {"ecg": 250, "ppg": 100, "imu": 50},
  "imu_scale": {"acc_lsb_per_g": 8192.0, "gyro_lsb_per_dps": 65.5},
  "sensors": {"max30102": true, "mpu6050": true, "oled": true},
  "status": {"heap": 151000, "min_heap": 140000, "rssi": -58, "dropped": 0,
             "last_rtt_ms": 64, "uptime_ms": 172050, "ppg_lost": 0},
  "buttons": {"start": false, "reset": false},
  "ecg": [2051, 2049, ...1000 values, 12-bit ADC 0-4095],
  "ecg_lo": "0000...1000 digits: 0 = pads OK, 1 = LO+ high, 2 = LO- high, 3 = both",
  "ppg_red": [95012, ...about 400 values, 18-bit],
  "ppg_ir":  [120344, ...same count as ppg_red],
  "imu": [[ax, ay, az, gx, gy, gz], ...about 200 rows, raw int16],
  "imu_t": [0, 20, 40, ...ms since t0_ms for each IMU row]
}
```
* `session_id`: random per power-on. `seq`: 1, 2, 3, ... per session.
* `buffered: true` = this window waited in the offline queue (the laptop logs it, but it does not drive the live screen or the health check).
* `status.last_rtt_ms` = round-trip time of the **previous** POST, measured by the ESP32.

## Reply JSON (laptop -> ESP32), about 300 bytes

```json
{
  "session_id": "3fa2c91b7d0e4a11", "seq": 42,
  "status": "OK",                       // OK | NO_MODEL | TEST | ERROR
  "prediction": "KEEP_STILL",           // one of the 4 recommendations
  "source": "model",                    // model | model_SYNTHETIC | rule | rule_baseline | test
  "oled_msg": "Rest your hand",         // max 20 characters
  "hr": 72.4,                           // bpm over the last 12 s, or null
  "quality": 81,                        // 0-100 (Model 1 probability of ACCEPT), or -1
  "processed_at": 1765913000.123, "proc_ms": 6.1,
  "phase": "HEALTH_RUNNING",            // LIVE | HEALTH_WAIT | HEALTH_RUNNING | HEALTH_DONE | HEALTH_FAILED
  "progress": 40, "remaining_s": 36,
  "result": null                        // in HEALTH_DONE: {"hr", "spo2", "rmssd", "rested", "quality"}
}
```

## Sequence and freshness rules

1. The ESP32 **accepts a reply only if** `session_id` equals its own and `seq` equals the window it just sent. Anything else is ignored (printed as "ignored reply").
2. A reply is **current** only if it is younger than 10 s (`STALE_RESULT_MS`) **and** belongs to one of the last 2 completed windows. Otherwise the OLED shows **STALE** and all LEDs are off.
3. If the POST fails (timeout, connection refused, HTTP 5xx), the ESP32 keeps the window and retries every 1.5 s; new windows wait in the queue (max ~4). When the queue is full the oldest is dropped and `dropped` increases.
4. HTTP 4xx = the server rejected that window (bad data). It is not retried.
5. The laptop rules before ML: no PPG samples -> `REPEAT_MEASUREMENT`; ECG leads off in more than 20% of the window -> `REPOSITION_SENSOR` with `source: "rule"`.
6. If no trained Model 1 exists, the rule baseline answers with `status: "NO_MODEL"`, `source: "rule_baseline"`, and the OLED shows a small **RULE** tag.

## Why HTTP polling for the dashboard (no WebSockets)
The ESP32 delivers one window every 4 s, so the dashboard polling `/api/live` twice per second is already fast enough, and plain HTTP needs no extra library or server mode. WebSockets would only save a little delay and add complexity, so they were not added.
