# ML pipeline

Notebook: `ml/notebooks/PulseGuard_ML.ipynb` (research). Live use: `backend/app.py` (normal Python program).
Both import **`backend/features.py`**, so features are computed by the same code, in the same order.

## Model 1: signal quality (Decision Tree)

**Window:** 4 s (1000 ECG, ~400 PPG, ~200 IMU samples), non-overlapping.

| # | Feature | Computed as | Why it helps |
|---|---|---|---|
| 1 | `ppg_ac_dc_ratio` | (95th - 5th percentile of 0.5-4 Hz band-passed IR) / IR DC level | Normal contact gives a small, steady pulse (around 1%). Loose contact gives a tiny pulse; a finger going on/off gives a huge swing |
| 2 | `ir_dc_level` | mean raw IR value | Low = no finger, finger not covering the LEDs, or light leak |
| 3 | `peak_interval_cv` | std / mean of PPG peak-to-peak intervals (1.0 if < 3 peaks) | Real heartbeats are fairly regular; motion and noise create irregular "peaks" |
| 4 | `ppg_snr_db` | power within +-0.2 Hz of the main pulse frequency and its 2nd harmonic vs. the rest of 0.5-8 Hz (Welch spectrum) | A clean pulse has most power at the heart rate |
| 5 | `acc_mag_std_g` | standard deviation of the acceleration magnitude (g) | Direct measure of hand movement (survey: movement was the most-cited cause) |
| 6 | `gyro_energy_dps2` | mean squared angular speed after removing the gyro offset | Rotations of the wrist that the accelerometer can miss |

**Rules before ML (not learned):** no PPG data -> `REPEAT_MEASUREMENT`; ECG leads off > 20% of the window -> `REPOSITION_SENSOR`.

**Baselines (proposal):**
(a) rule baseline `backend/baseline.py` (thresholds fixed before data collection, never used as labels),
(b) Decision Tree on features 1-4 (PPG only),
(c) Decision Tree on all 6 features (PPG + MPU6050).

## Model 2: resting state (Decision Tree)
60-s segments (15 windows, same as the live health check) from `M2` recordings. Features: ECG heart rate, SDNN, RMSSD (`backend/hrv.py`: R-peaks by simplified Pan-Tompkins, RR 300-2000 ms, intervals differing > 20% from the median removed, differences only between neighbouring valid intervals). Labels `RESTED` / `NOT_RESTED` from the protocol.

## Evaluation rules
* **Leave-one-subject-out (LOSO):** the test person is never in training. Windows are non-overlapping and a whole person is held out, so windows from one recording never appear in both train and test.
* **Tuning on validation only:** `max_depth` in {2, 3, 4, 5, 6, None}, `min_samples_leaf` in {1, 3, 5, 10}, `class_weight` in {None, balanced}, chosen by GroupKFold inside the training people.
* **Metrics:** accuracy, macro precision, macro recall, macro-F1, per-class report, confusion matrix. Class imbalance discussed with the class-count plot and `class_weight="balanced"`.
* **Final model:** retrained on all participants with parameters chosen by GroupKFold, tree plotted, saved with Joblib.

## Saved model bundle
`ml/models/model1_signal_quality.joblib` and `model2_resting_state.joblib` contain: the model, `feature_names` (exact order), classes, parameters, preprocessing (sampling rates, window length, cleaning rule), training date, participant/sample counts, LOSO results and a `synthetic` flag.
At start-up `backend/models.py` compares `feature_names` with `features.py` and **refuses to start** if they differ. A model with `synthetic: true` is loaded only with loud warnings and a SYNTHETIC banner on the dashboard; the notebook saves synthetic models in `ml/models/SYNTHETIC_test_only/`, which the server never reads.

## Heart rate comparison
12-s pieces from still recordings: PPG HR vs AD8232 ECG HR recorded at the same time. MAE, RMSE, bias, 95% limits of agreement, Bland-Altman plot. The AD8232 is a single-lead hobby module: this is a reference comparison, not a medical validation.

## Results status
**No results exist yet.** Every table in `ml/results/` will be produced by the notebook from your recordings. The notebook was run here only on SYNTHETIC data to check that the code runs; those outputs were deleted.
