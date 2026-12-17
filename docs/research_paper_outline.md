# Research paper outline (IEEE conference style)

> All results are placeholders (**TBD**). Fill them only from `ml/results/` and your evaluation checklist.

**Title (suggested):** PulseGuard: An ESP32-Based PPG, ECG and Motion Monitoring System with Machine-Learning Signal-Quality and Health Recommendations

**Authors:** Group 03 members, Department of CSE/EEE, AIUB.

**Abstract (150-200 words):** problem (unreliable low-cost PPG readings, survey: 70% experienced unreliable readings, 67.5% named movement); method (ESP32 with MAX30102, MPU6050, AD8232; laptop Decision Trees; rules for lifestyle advice); evaluation (N = TBD adults, leave-one-subject-out); results (macro-F1 TBD vs. rule baseline TBD and PPG-only TBD; HR MAE vs ECG TBD bpm; RTT TBD ms); conclusion; "educational prototype, not a medical device".

**Index Terms:** photoplethysmography, signal quality, ESP32, decision tree, motion artifacts, SDG-3.

## I. Introduction
Motivation (SDG-3, SDG-9), low-cost PPG problems, survey summary (40 respondents, key percentages from the proposal), contribution list (1. combined PPG+IMU recommender with four actions; 2. person-wise evaluation against two baselines; 3. ECG-referenced HR comparison; 4. sourced, rule-based lifestyle advice with a quality gate).

## II. Related Work
Groups from the proposal: signal-quality assessment [1], [10]-[12]; motion-artifact reduction [2], [4], [5], [13], [14]; device validation [3]; low-cost/embedded sensing [6]-[9], [15]. Research gap paragraph (from proposal, updated: inference on a connected laptop).

## III. System Design
A. Hardware (table of parts, pin plan, safety). B. Firmware (FreeRTOS tasks, sampling rates, windows, buffering, I2C sharing). C. Communication (JSON protocol, sequence/staleness rules). D. Laptop server (pipeline, rules before ML). E. Dashboard and report.

## IV. Methods
A. Participants and protocol (N = TBD, consent, exclusion criteria). B. Signal processing (filters, peak detection, HRV, uncalibrated SpO2). C. Features (Table: 6 features + rationale). D. Models (Decision Trees, hyper-parameter search). E. Baselines (rule, PPG-only). F. Evaluation (LOSO, metrics, Bland-Altman). G. Health rules (table with sources, quality gate, emergency rule).

## V. Results
- Table II: Model 1 LOSO comparison (accuracy, macro-P, macro-R, macro-F1) - **TBD**
- Fig. 3: confusion matrices - **TBD**
- Table III: per-class results - **TBD**
- Table IV: Model 2 LOSO - **TBD**
- Fig. 4: Bland-Altman PPG vs ECG HR - **TBD**; MAE/RMSE/bias - **TBD**
- Table V: system performance: feature time, inference time, RTT median/p95, packet loss, ESP32 heap and flash, model size - **TBD**
- Table VI: hardware cost from receipts - **TBD**
- Recommendation success rate - **TBD**

## VI. Discussion
Does motion help (c vs b)? Does learning beat rules (b/c vs a)? Class confusions and why. Limitations: small N, young healthy adults only, lab conditions, AD8232 is not clinical, ultra-short HRV, SpO2 uncalibrated, labels from conditions, live use needs laptop + Wi-Fi (55% wanted offline). Ethics and safety.

## VII. Conclusion and Future Work
Summary; future: on-device inference on the ESP32 (e.g. exporting the tree to C), more and more diverse participants, skin-tone analysis, calibrated SpO2 with a reference oximeter, battery-only standalone mode.

## References
The 15 proposal references (DOIs checked, see `docs/references_check.md`) plus the guideline sources in `docs/health_rules.md` and the WHO BMI consultation (Lancet 2004).
