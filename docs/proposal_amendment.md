# Proposal amendment note

**To:** Md. Sajid Hossain, Course Teacher, Microprocessor and Embedded Systems (4103), Section E, Fall 2026-27
**From:** Group 03: Fairuz Faiyaz (23-54707-3), Md Mahmud Hasan (23-54695-3), Sahriar Nazim Nehal (23-50949-1), Md. Shakib Ul Hasan Showad (23-50724-1), Mirza Mohammad Rakib (23-53160-3)
**Project:** PulseGuard (proposal submitted 5 November 2026)
**Date:** ____ (fill in)

Respected Sir,

After submitting our proposal we changed the design of PulseGuard. We are writing to tell you every change and the reason for it, and to ask for your approval. The research problem, the survey findings, the literature review, the research gap, the four signal-quality recommendations, the rule-based and PPG-only baselines and the SDG-3/SDG-9 alignment stay the same.

## 1. Summary of the changes

| # | Proposal (5 Nov 2026) | Now | Why |
|---|---|---|---|
| 1 | Arduino Mega 2560 for sensing + ESP32 for Wi-Fi, connected by UART with a level shifter | **One ESP32 DevKit V1 only** | The ESP32 has enough I2C, ADC and processing power to read all sensors itself. One board removes the 5 V / 3.3 V level shifter, the UART link and its timing problems, and lowers cost and wiring errors. |
| 2 | Lightweight ML model running on the Mega (embedded inference) | **ML runs on a Windows laptop**. The ESP32 senses, displays and communicates | We added ECG and HRV processing, a second model and a health recommendation engine. Running and updating all of this on a microcontroller would take most of our time away from data collection and evaluation. On the laptop the same Python code is used for training and live use, which avoids training/deployment mismatch. |
| 3 | Optional dashboard hosted on the ESP32 | **Flask dashboard hosted on the laptop**, opened from the laptop or a phone on the same Wi-Fi | The dashboard now shows live waveforms, a step-by-step health check, history and a PDF report. That is too large for the ESP32's memory. |
| 4 | Reference device: "ECG module or validated pulse oximeter" | **AD8232 single-lead ECG module** | We do not have a validated pulse oximeter. The AD8232 was bought. It is a hobby module, so the heart-rate comparison is a *reference comparison*, not a medical validation. |
| 5 | Signal-quality recommendation only | Signal-quality recommendation **plus** a health-and-lifestyle recommendation after a good reading | You told us that part 1 alone is not enough. Part 2 combines a short health form with the measured values and gives prioritised, sourced lifestyle advice. |
| 6 | Objective: measure RAM, flash and latency of the ML on the Mega | Measure **laptop** feature-extraction and inference time, **ESP32 free heap and flash use**, and **Wi-Fi round-trip time** | The ML is no longer on the microcontroller, so those are the resources that matter now. |
| 7 | Sensors: MAX30102 + MPU6050 | MAX30102 + MPU6050 **+ AD8232 ECG** + SSD1306 OLED, 4 LEDs, 2 switches | ECG gives the reference heart rate and HRV for Model 2. LEDs and switches make the device usable without the dashboard. |
| 8 | One ML model | **Model 1** (signal quality, Decision Tree) and **Model 2** (rested / not rested from ECG HRV, Decision Tree) | Model 2 provides the ML part of the health check. The advice itself is made by transparent rules, not by ML. |

## 2. Sections, objectives and figures affected

* **Title.** The title says "Embedded Machine Learning-Based". The ML now runs on a PC, so this is no longer accurate. We suggest:
  *"PulseGuard: An ESP32-Based Physiological Monitoring System with Machine-Learning Signal-Quality and Health Recommendations for Good Health and Well-Being"*.
  If the title cannot be changed, we will explain in the report that the *embedded* part is the ESP32 sensing, timing, display and communication, and that inference runs on a connected laptop.
* **Introduction** (paragraphs 2-3): replace the Mega + ESP32 description with the single-ESP32 + laptop design.
* **Primary Objective 1:** "using an ESP32, a MAX30102 PPG sensor, an MPU6050 motion sensor and an AD8232 ECG module to collect synchronized PPG, ECG and movement data, sent over Wi-Fi to a laptop".
* **Primary Objective 2:** the model runs on the laptop; add Model 2 and the health recommendation.
* **Secondary Objective 2:** reference device = AD8232 ECG (reference comparison only).
* **Secondary Objective 3:** OLED + LEDs on the device, dashboard on the laptop (not ESP32-hosted).
* **Secondary Objective 4:** replaced by: measure laptop inference latency, ESP32 heap/flash use and Wi-Fi round-trip time (and power, if equipment permits).
* **Block diagram (page 12):** replaced by the diagram in `docs/system_architecture.md` (no Mega, no UART/level shifter, ESP32 at the centre, laptop for ML and dashboard, AD8232 added).
* **Project Outcome items 3 and 5:** "lightweight on-board machine-learning model" and "dashboard served by the ESP32" are replaced as above.
* **Table 1 (evaluation matrix), row "Embedded Implementation and Resource Efficiency":** PulseGuard keeps the embedded sensing and resource measurements, but we will not claim on-device inference.
* **Timeline (pages 14-15):** the Gantt chart ends at proposal submission. We will add the implementation phases (hardware tests, data collection, training, integration, evaluation, report).

## 3. Offline operation: an honest trade-off

In our survey, **55%** of respondents wanted offline operation, and the proposal said the core recommendation would work "without continuous cloud connectivity". The new design still uses **no internet and no cloud**: everything runs on a local Wi-Fi network between the ESP32 and a laptop. However, **live recommendations now need the laptop and the Wi-Fi link**. If the link is lost, the ESP32 keeps sampling, buffers up to about 16 seconds of data, shows a clear "PC OFFLINE" warning, never shows an old recommendation as current, and still performs simple local checks (finger present, ECG pads attached). A phone hotspot can replace the router. We will discuss this limitation in the report and name on-device inference as future work.

## 4. Survey participants are not experiment participants

The 40 survey respondents only answered the online questionnaire. They are **not** participants of the hardware experiments. Hardware data will be collected separately from adult volunteers who give written consent (see `docs/dataset_protocol.md`). Note also that 7.5% of survey respondents were under 18; PulseGuard itself will only be used with adults.

## 5. What does not change

Research problem and survey findings; literature review and research gap; the four recommendations (keep still, reposition, repeat, accept); comparison with a rule-based baseline and a PPG-only baseline; person-wise evaluation; honest reporting with no improvement assumed in advance; educational-prototype status (not a medical device); SDG-3 and SDG-9 alignment.

We would be grateful for your feedback and approval.

Respectfully,
Group 03
