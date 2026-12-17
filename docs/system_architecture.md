# System architecture

> Status: written and compile-checked, **untested on real hardware**.

## 1. Block diagram

```mermaid
flowchart LR
    subgraph Body["Seated adult volunteer"]
        F[Fingertip]
        C[Chest / wrists: 3 ECG pads]
        H[Hand movement]
    end
    subgraph Device["PulseGuard device (power bank only while pads are on)"]
        MAX[MAX30102 PPG<br/>Red + IR, 100 Hz]
        AD[AD8232 ECG<br/>250 Hz + LO+/LO-]
        MPU[MPU6050<br/>accel + gyro, 50 Hz]
        ESP[ESP32 DevKit V1<br/>sampling, 4 s windows,<br/>basic checks, Wi-Fi]
        OLED[SSD1306 OLED<br/>animations]
        LED[4 LEDs]
        SW[2 switches]
    end
    subgraph PC["Windows 11 laptop (same Wi-Fi)"]
        API[Flask server<br/>/predict /health /status]
        SP[Shared feature module<br/>features.py]
        M1[Model 1<br/>Decision Tree: signal quality]
        M2[Model 2<br/>Decision Tree: rested?]
        HR[health_rules.py<br/>transparent rules]
        DB[(CSV / JSONL logs)]
        DASH[Dashboard + PDF report]
        NB[Jupyter notebook<br/>training]
    end
    PHONE[Phone browser]

    F --> MAX
    C --> AD
    H --> MPU
    MAX -- I2C --> ESP
    MPU -- I2C --> ESP
    AD -- ADC1 GPIO34 --> ESP
    ESP -- I2C --> OLED
    ESP --> LED
    SW --> ESP
    ESP -- "HTTP POST JSON (Wi-Fi)" --> API
    API -- "reply: recommendation, HR, phase" --> ESP
    API --> SP --> M1
    SP --> M2
    M2 --> HR
    API --> DB
    DB --> NB
    NB -- "model .joblib files" --> M1
    NB --> M2
    API --> DASH
    DASH --> PHONE
```

## 2. Data flow of one window

```mermaid
sequenceDiagram
    participant S as Sensors
    participant E as ESP32
    participant L as Laptop (Flask)
    participant D as Dashboard
    S->>E: ECG every 4 ms, IMU every 20 ms, PPG FIFO every 20 ms
    Note over E: 1000 ECG samples = 4 s -> window complete (seq = n)
    E->>L: POST /predict {session_id, seq n, ecg, ppg, imu, status}
    Note over L: parse -> 6 features -> rules -> Model 1 -> HR (12 s) -> log -> health-check step
    L-->>E: {session_id, seq n, prediction, oled_msg, hr, quality, phase, progress, result}
    Note over E: accept only if session_id and seq match; older than 10 s = stale
    E->>E: OLED animation + LED
    D->>L: GET /api/live (twice per second)
    L-->>D: latest result, waveforms, device status
```

## 3. Operational flowchart

```mermaid
flowchart TD
    A[Power on from power bank] --> B[Boot animation]
    B --> C{Sensors answer on I2C?}
    C -- some missing --> C2[Show X next to the sensor, continue]
    C -- all OK --> D
    C2 --> D[Connect to Wi-Fi]
    D --> E{Laptop /health answers?}
    E -- no --> E2[PC OFFLINE screen, keep sampling and buffering]
    E -- yes --> F[Live signal check every 4 s]
    E2 --> E
    F --> G{Reply fresh and seq matches?}
    G -- no --> G2[STALE screen, LEDs off]
    G -- yes --> H[Show recommendation + LED]
    H --> I{Health form submitted on dashboard?}
    I -- no --> F
    I -- yes --> J[Press Switch 1]
    J --> K[Countdown: only ACCEPT windows count]
    K -- 60 s of good data --> L[Results on OLED + dashboard advice + PDF]
    K -- too long / Switch 2 --> F
    L -- Switch 2 --> F
```

## 4. Why the firmware uses FreeRTOS tasks

| Task | Core | Priority | Period | Uses I2C? | Why separate |
|---|---|---|---|---|---|
| `ecgTask` | 1 | 5 (highest) | 4 ms (`vTaskDelayUntil`) | no (ADC only) | ECG must be sampled at a steady 250 Hz. Nothing else can delay it. |
| `i2cSensorTask` | 1 | 4 | 20 ms | yes (mutex) | Reads MPU6050 and empties the MAX30102 FIFO. The MAX30102 times its own samples, and its FIFO holds 320 ms, so a few ms of waiting loses nothing. |
| `displayTask` | 1 | 2 | ~40 ms | yes (mutex, 8 short strips) | Animations. Draws in RAM, then sends 8 strips of 128 bytes (~3 ms each) and releases the bus between strips. |
| `networkTask` | 0 | 1 | when a window is ready | no | HTTP POST can block for seconds. On core 0 (next to the Wi-Fi driver) it never delays sampling. |
| `loop()` | 1 | 1 | 10 ms | no | Buttons, LEDs, debug prints. |

A plain `loop()` without tasks would stop sampling every time the OLED refreshed (~25 ms) or an HTTP request waited for the laptop (up to 3 s). That is why the tasks clearly help here.

## 5. Memory plan (ESP32)

* One window = ~9.6 KB (1000 ECG + 1000 lead-off flags + up to 440 Red/IR + up to 220 x 6 IMU values).
* 6 windows = ~58 KB on the heap: 1 being filled, 1 being sent, up to 4 waiting (16 s of offline buffer).
* JSON buffer 36 KB. The compile here reported 52 KB of global variables, leaving ~275 KB for heap and stacks before Wi-Fi starts. Check the real numbers in the Serial Monitor (`free heap`) on your board.
* If the laptop is offline for more than ~16 s, the **oldest** window is dropped and counted (`dropped` in the status).

## 6. Risks

| Risk | Effect | What we do |
|---|---|---|
| MAX30102 board pulls SDA/SCL up to 1.8 V | ESP32 may misread the bus | Measure first (wiring guide), fix the jumper / resistors, level converter only if needed |
| I2C bus shared by 3 chips | OLED could delay sensor reads | Mutex + strip-wise OLED updates, MAX30102 FIFO, ECG on ADC |
| ECG leakage current through a mains-connected laptop | Safety | Power bank only while pads are on (rule repeated in every guide) |
| Wi-Fi drops | No live recommendation | Buffering, PC OFFLINE screen, stale results never shown as current, phone hotspot backup |
| Too few participants | Weak, unstable results | 8 participants recommended, person-wise testing, honest reporting |
| Labels from conditions are imperfect (e.g. a "still" window that was not still) | Label noise | Clear protocol, operator watches, discard rules decided in advance |
| SpO2 without calibration | Misleading number | Always labelled "experimental, uncalibrated"; never used for a claim |
| Synthetic data mistaken for results | Academic misconduct | SYNTHETIC banners everywhere; synthetic models saved to a separate folder the server ignores |
