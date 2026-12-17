<div align="center">

<img src="docs/assets/hero.svg" alt="PulseGuard: one ESP32, PPG + ECG + motion, machine learning on your laptop" width="100%"/>

<br/>

<a href="START_TO_END_GUIDE.md"><img src="https://img.shields.io/badge/START%20HERE-Beginner%20guide-f43f5e?style=for-the-badge&logo=bookstack&logoColor=white" alt="Start here"/></a>
<a href="docs/system_architecture.md"><img src="https://img.shields.io/badge/Architecture-Diagrams-8b5cf6?style=for-the-badge&logo=diagramsdotnet&logoColor=white" alt="Architecture"/></a>
<a href="docs/wiring_guide.md"><img src="https://img.shields.io/badge/Wiring-Pin%20map-0ea5e9?style=for-the-badge&logo=espressif&logoColor=white" alt="Wiring"/></a>

<br/>

![ESP32](https://img.shields.io/badge/ESP32-Arduino%20core%203.3-E7352C?logo=espressif&logoColor=white)
![FreeRTOS](https://img.shields.io/badge/FreeRTOS-4%20tasks-2b9348)
![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.10-F7931E?logo=scikitlearn&logoColor=white)
![Chart.js](https://img.shields.io/badge/Chart.js-4.6-FF6384?logo=chartdotjs&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-22c55e)
![Status](https://img.shields.io/badge/Hardware%20test-pending-f59e0b)

**A single-board health monitor that checks its own signal quality before it trusts a reading.**

<sub>AIUB · Embedded Systems (Course 4103, Section E) · Group 03</sub>

</div>

---

## ✨ Why PulseGuard is different

Cheap pulse sensors give confident numbers even when the finger is moving or badly placed. PulseGuard asks **"is this signal good enough?"** first, and only then measures.

<table>
<tr>
<td width="33%" valign="top">

### 🫀 Three sensors, one board

PPG (MAX30102), single-lead ECG (AD8232) and motion (MPU6050) on **one ESP32**, sampled by real-time **FreeRTOS** tasks on two cores.

</td>
<td width="33%" valign="top">

### 🧠 Two ML models

**Model 1** grades every 4-second window: *accept, keep still, reposition, repeat*.
**Model 2** says *rested / not rested* from ECG heart rate and HRV.

</td>
<td width="33%" valign="top">

### 📊 Live dashboard

Dark glass UI with live waves, a guided **60-second health check**, history, CSV export and a **PDF report**, all served from your laptop.

</td>
</tr>
<tr>
<td valign="top">

### 💡 Explained advice

Health and lifestyle tips with a **priority**, a **"why"** and a **verified source** (WHO, CDC, AHA, NHS, FDA). Emergency banner with **999**.

</td>
<td valign="top">

### 📶 Rides out Wi-Fi drops

The ESP32 keeps the last few windows while Wi-Fi is down and sends them when it comes back. Old results are never shown as new.

</td>
<td valign="top">

### 🔒 Private by design

Local Wi-Fi only. No cloud, no accounts, no paid services. Secrets and raw health data never enter Git.

</td>
</tr>
</table>

---

## 🔄 Architecture at a glance

<img src="docs/assets/pipeline.svg" alt="Sensors to ESP32 to laptop and back" width="100%"/>

<details>
<summary><b>Show the step-by-step sequence (Mermaid)</b></summary>

```mermaid
sequenceDiagram
    autonumber
    participant S as Sensors
    participant E as ESP32 (FreeRTOS)
    participant L as Laptop (Flask)
    participant D as Dashboard
    S->>E: ECG, PPG, motion samples
    E->>E: Pack a 4 s window with a sequence number
    E->>L: POST /predict (JSON)
    L->>L: Features → Model 1 → Model 2 → health rules
    L-->>E: Label, heart rate, advice
    E->>E: OLED screen + LEDs
    L-->>D: Live charts, health check progress
```

</details>

---

## 📈 What it senses

<img src="docs/assets/signals.svg" alt="PPG, ECG and motion signals (illustration)" width="100%"/>

| Signal | Sensor | Used for |
| --- | --- | --- |
| **PPG** (red + IR light) | MAX30102 | Heart rate, signal quality, experimental SpO2 (uncalibrated) |
| **ECG** (single lead) | AD8232 | Reference heart rate, HRV (SDNN, RMSSD), Model 2 |
| **Motion** (accel + gyro) | MPU6050 | Detecting movement that spoils a reading |

---

## 📟 On the device

<div align="center">
<img src="docs/assets/oled.svg" alt="OLED screens cycling" width="560"/>
</div>

<table align="center">
<tr><th>LED</th><th>GPIO</th><th>Meaning</th></tr>
<tr><td>🟢 Green</td><td>25</td><td>Accept reading</td></tr>
<tr><td>🔵 Blue</td><td>26</td><td>Keep still</td></tr>
<tr><td>🔴 Red</td><td>27</td><td>Reposition sensor</td></tr>
<tr><td>🔴 Red</td><td>13</td><td>Repeat measurement</td></tr>
</table>

---

## 🧠 The machine learning

```mermaid
flowchart LR
    W[4 s window] --> F1[6 quality features<br/>AC/DC, IR level, beat regularity,<br/>SNR, motion]
    F1 --> M1{{Model 1<br/>decision tree}}
    M1 -->|ACCEPT| F2[ECG HR · SDNN · RMSSD]
    M1 -->|KEEP STILL / REPOSITION / REPEAT| X[Ask the user to fix it]
    F2 --> M2{{Model 2<br/>decision tree}}
    M2 --> R[RESTED / NOT RESTED]
    R --> H[Health rules + sources]
```

- **Small, explainable decision trees** that a teacher can read, not a black box.
- Compared against **three baselines**: fixed rules, PPG-only features, PPG + motion.
- **Leave-one-subject-out** testing, so the score shows how it works on a *new* person.
- PPG heart rate checked against ECG with a **Bland–Altman** plot.
- The server **refuses to start** if a saved model's feature order doesn't match the code.

> **No results yet.** The team hasn't collected any data, so there are no accuracy numbers. The notebook fills `ml/results/` only from your own recordings. Synthetic data exists only to test the code and is always labelled **SYNTHETIC: NOT A RESULT**.

---

## 🚀 Quick start

<details open>
<summary><b>💻 Laptop (Windows PowerShell)</b></summary>

```powershell
cd PulseGuard
py -3.15 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
cd backend
python app.py
```

Open **<http://localhost:5000>**. No hardware yet? In a second window (venv active, in `PulseGuard`), run:

```powershell
python tools\fake_esp32.py
```

</details>

<details>
<summary><b>🔌 ESP32 (Arduino IDE)</b></summary>

1. Install the **esp32 by Espressif** board package (3.3.x) and the libraries **U8g2**, **SparkFun MAX3010x** and **ArduinoJson**.
2. In `firmware/esp32/pulseguard_main/`, copy `secrets.example.h` to `secrets.h` and fill in your Wi-Fi name, password and laptop IP.
3. Run the small test sketches in `firmware/esp32/tests/` first, one part at a time.
4. Upload `pulseguard_main.ino`.

The full order, with expected output for each test, is in the **[guide](START_TO_END_GUIDE.md)**.

</details>

<details>
<summary><b>🧪 Run the tests</b></summary>

```powershell
pip install pytest
python -m pytest -q
```

</details>

---

## ⚠️ ECG safety

> [!CAUTION]
> The AD8232 module has **no electrical isolation**.
>
> - Pads go on a person **only** while the ESP32 runs from a **power bank**.
> - Take the pads **off before** plugging in USB.
> - Healthy, consenting adults only. **No pacemakers** or other implanted devices.
>
> Full rules: [wiring guide](docs/wiring_guide.md) and [START_TO_END_GUIDE.md](START_TO_END_GUIDE.md).

---

## 🗂️ Repository map

```text
PulseGuard/
├─ firmware/esp32/
│  ├─ pulseguard_main/      main sketch: sensors, FreeRTOS tasks, OLED, Wi-Fi, buffer
│  ├─ tests/                one test sketch per part (I2C, each sensor, OLED, LEDs, Wi-Fi)
│  └─ communication_test/   ESP32 → laptop test message
├─ backend/                 Flask server, signal processing, models, rules, PDF, dashboard
├─ ml/notebooks/            training notebook (LOSO, baselines, Bland–Altman)
├─ ml/dataset · models · results/   empty until you collect data
├─ tools/                   synthetic data + fake ESP32 (code testing only)
├─ tests/                   pytest suite
└─ docs/                    architecture, wiring, protocol, ML, rules, troubleshooting
```

<details>
<summary><b>📌 Pin map</b></summary>

| Part | Pin | GPIO |
| --- | --- | --- |
| I2C bus (OLED, MAX30102, MPU6050) | SDA / SCL | 21 / 22 |
| MPU6050 | INT | 23 |
| AD8232 | OUTPUT · LO+ · LO− | 34 · 32 · 33 |
| LEDs | green · blue · red · red | 25 · 26 · 27 · 13 |
| Switches (optional) | Start · Reset | 18 · 19 |

All parts run on **3.3 V** with a common ground. Each LED has its own resistor.

</details>

<details>
<summary><b>🌐 Server endpoints</b></summary>

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Is the server alive? |
| GET | `/status` | Uptime, models loaded, counters, device, recording |
| POST | `/predict` | ESP32 sends a window, gets the answer |
| GET | `/api/live` | Live data for the dashboard |
| POST | `/api/health/start` · `/cancel` | Run the 60 s health check |
| GET | `/api/history/<user>` | Past checks |
| GET | `/api/report/<user>/<session>.pdf` | PDF report |
| POST | `/api/record/start` · `/stop` | Record labelled data |
| GET | `/api/export/...csv` | CSV exports |

</details>

---

## 📚 Documentation

| | |
| --- | --- |
| 📘 [START_TO_END_GUIDE.md](START_TO_END_GUIDE.md) | From the unopened box to the demo, for beginners |
| 📝 [Proposal amendment](docs/proposal_amendment.md) | What changed from the approved proposal, and why |
| 🏗️ [System architecture](docs/system_architecture.md) | Tasks, memory, diagrams |
| 🔌 [Wiring guide](docs/wiring_guide.md) | Pins, checks before power-on, pad placement |
| 📡 [Communication protocol](docs/communication_protocol.md) | JSON format for each window |
| 🧪 [Dataset protocol](docs/dataset_protocol.md) | Consent, sessions, labels |
| 🤖 [ML pipeline](docs/ml_pipeline.md) | Features, models, evaluation |
| 💡 [Health rules](docs/health_rules.md) | Every rule with its source |
| 🛠️ [Troubleshooting](docs/troubleshooting.md) | When something doesn't work |
| ✅ [Evaluation checklist](docs/evaluation_checklist.md) · 📄 [Paper outline](docs/research_paper_outline.md) · 🔎 [Reference check](docs/references_check.md) | |

---

## 🧭 Project status

| Part | Status |
| --- | --- |
| Firmware (main + 8 test sketches + communication test) | ✅ Written · ✅ compiles · ⏳ not yet run on the team's hardware |
| Laptop server, dashboard, PDF report | ✅ Written · ✅ automated tests pass (synthetic data) |
| ML notebook | ✅ Written · ⏳ waiting for real recordings |
| Data collection | ⏳ Not started |
| Results (accuracy, latency) | ⏳ None yet: only from real measurements |

> The design changed from the approved proposal: **one ESP32** instead of several, with ML on the laptop. See the **[proposal amendment](docs/proposal_amendment.md)**.

---

<div align="center">

**Not a medical device.** PulseGuard is a student learning project and does not diagnose anything.<br/>
In an emergency in Bangladesh, call **999**.

<sub>MIT License · Made by AIUB Group 03 · Chart.js is included under its MIT license</sub>

</div>
