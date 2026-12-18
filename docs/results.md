# PulseGuard - Results of the first data round (18 December 2026)

All numbers below come from the team's **own recordings**, made on 18 December 2026 with the working prototype.
They are copied from the notebook outputs in `ml/results/`. Nothing here is synthetic.
This is a **first, small pilot**. Read the limitations before quoting any number.

## 1. What was recorded

| | Model 1 (signal quality) | Model 2 (resting state) |
|---|---|---|
| Participants with data | 1 person with all 4 conditions (P01), plus 2 short extra recordings saved as `P1` and `p04` | 7 people recorded (P02, P03, P05, P06, P08, P09; P06 only NOT_RESTED) |
| Recordings | 11 (one of them empty, one with only 3 windows) | 13 |
| Usable data | 148 windows of 4 s | **5** segments of 60 s (P02: 1 RESTED + 2 NOT_RESTED, P09: 1 + 1) |
| Windows per class | ACCEPT 79, REPEAT 27, KEEP_STILL 26, REPOSITION 16 | RESTED 2, NOT_RESTED 3 |

Why so few Model 2 segments: a segment needs 15 good windows (60 s) in a row. Many recordings had only 10-13 windows.

## 2. Model 1 - signal quality (leave-one-subject-out)

![Model 1 confusion matrices](../ml/results/model1_confusion_matrices.png)

| System | Accuracy | Macro-F1 |
|---|---|---|
| (a) Rule baseline | 0.500 | 0.344 |
| (b) PPG-only decision tree | 0.466 | 0.193 |
| (c) PPG + MPU6050 decision tree | 0.345 | 0.153 |

**Honest reading:** in this pilot the decision trees did **not** beat the simple rules.
The "person-wise" test had 3 groups (`P01`, `P1`, `p04`), but only P01 recorded every condition, so each fold
tested on conditions the model had barely seen. These numbers say more about the dataset than about the method.

Feature medians per class (from the notebook) show that the PPG features separate the classes
(e.g. AC/DC ratio 0.004 for ACCEPT vs 0.277 for REPEAT), but the **motion feature hardly changes**
(acceleration std 0.006-0.007 g in every class). The MPU6050 was not moving together with the finger,
so it could not see the hand movement.

Final tree: depth 4, 12 leaves, 5.7 KB file. Feature extraction 4.3 ms and Model 1 inference 0.14 ms per window on the laptop.

## 3. Model 2 - rested / not rested

| System | Accuracy | Macro-F1 | Data |
|---|---|---|---|
| Model 2 decision tree (LOSO) | 1.00 | 1.00 | 5 segments, 2 people |

**Do not present 1.00 as a result.** Five segments from two people cannot show how the model works on a new person.
In addition, the ECG input was noisy (section 4), so the heart rate and HRV values the tree learned from are not reliable.

## 4. ECG quality and PPG vs ECG heart rate

![Bland-Altman](../ml/results/bland_altman_hr.png)

| Measure | Value |
|---|---|
| Pairs (12 s segments) | 50 |
| Mean absolute difference | 36.1 bpm |
| Bias (PPG - ECG) | -26.2 bpm |
| 95 % limits of agreement | -100.1 to +47.6 bpm |

The ECG heart rate was much higher than the PPG heart rate (for example 131 vs 88 bpm in one health check).
Analysis of the raw ECG showed the cause: the strongest frequency in the ECG was **50 Hz (mains hum)**,
which drove the AD8232 output to the ADC limits (0 and 4095) for a large part of every recording,
and also made the LO+/LO- "leads off" pins switch at 50 Hz. The R-peak detector then counted noise as beats.
So in this round **the PPG heart rate is the more trustworthy value**, and ECG-based numbers (ECG HR, SDNN, RMSSD, Model 2) are not valid yet.

## 5. What worked

* The complete chain runs end to end: three sensors on one ESP32 with FreeRTOS, 4-second windows over Wi-Fi,
  feature extraction + decision tree on the laptop, reply back to the OLED and LEDs.
* Round trip ESP32 -> laptop -> ESP32: about 143 ms (dashboard device panel), Wi-Fi -57 dBm.
* Dashboard, guided 60-second health check, history, data collection, PDF report and sourced advice all work.
* PPG features clearly differ between good and bad finger placement.

## 6. Limitations

1. Model 1 data effectively from one person; participant IDs not consistent (`P01`, `P1`, `p04`).
2. Model 2 trained on 5 segments from 2 people.
3. ECG affected by 50 Hz mains interference; ECG-based values not valid.
4. MPU6050 not mechanically coupled to the finger sensor.
5. SpO2 is uncalibrated (readings of 88-100 %); it must not be used as a measurement.
6. Short recordings (under 60 s) were common.

## 7. Next data round (planned)

1. Reduce hum: laptop charger unplugged, fresh gel pads, right-leg (green) pad on, short twisted leads, power bank only.
   Check that the dashboard ECG shows clear spikes before recording.
2. Fix the MPU6050 and MAX30102 together on one small board or strap on the hand.
3. 6-8 participants with IDs `P01`-`P08`, each doing all 4 Model 1 conditions x 2 and Model 2 for 2 min + 2 min.
4. Re-run the notebook and replace this page with the new numbers.
