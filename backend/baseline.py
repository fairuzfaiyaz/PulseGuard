"""
PulseGuard - baseline.py
Baseline (a) from the proposal: a simple RULE-BASED recommender.

The thresholds below were chosen BEFORE collecting any data, from the
sensor test values and common sense. They are NOT tuned on test data.
The notebook compares this baseline with the Decision Trees. Its output is
never used as a training label (that would be circular: the model would
just learn to copy the rules).

The live server also uses these rules when no trained model exists yet,
and then labels every answer "rule_baseline" so nobody mistakes it for ML.
"""
from __future__ import annotations

# Starting thresholds (edit after looking at YOUR sensor tests, never after looking at test results)
FINGER_IR_MIN = 50000.0        # IR level below this = no finger / sensor not touching
MOTION_ACC_STD_MAX = 0.05      # g
MOTION_GYRO_ENERGY_MAX = 100.0 # (deg/s)^2
ONOFF_AC_DC_MAX = 0.20         # very large pulse/level ratio = finger lifted on and off
NOISY_SNR_MIN_DB = 0.0         # below this the pulse is buried in noise
IRREGULAR_CV_MAX = 0.25        # very irregular "beats" = unusable window


def rule_based_predict(f: dict) -> str:
    """Return one of the four recommendations from a Model 1 feature dict."""
    if f["ir_dc_level"] < FINGER_IR_MIN:
        return "REPOSITION_SENSOR"
    if f["ppg_ac_dc_ratio"] > ONOFF_AC_DC_MAX:
        return "REPEAT_MEASUREMENT"
    if f["acc_mag_std_g"] > MOTION_ACC_STD_MAX or f["gyro_energy_dps2"] > MOTION_GYRO_ENERGY_MAX:
        return "KEEP_STILL"
    if f["ppg_snr_db"] < NOISY_SNR_MIN_DB:
        return "REPOSITION_SENSOR"
    if f["peak_interval_cv"] > IRREGULAR_CV_MAX:
        return "REPEAT_MEASUREMENT"
    return "ACCEPT_READING"


def rule_quality_score(f: dict) -> int:
    """A rough 0-100 score for the rule mode (higher SNR and less motion = higher)."""
    snr_part = max(0.0, min(1.0, (f["ppg_snr_db"] + 5.0) / 20.0))
    motion_part = max(0.0, 1.0 - f["acc_mag_std_g"] / (2 * MOTION_ACC_STD_MAX))
    finger_part = 1.0 if f["ir_dc_level"] >= FINGER_IR_MIN else 0.0
    return int(round(100 * finger_part * (0.6 * snr_part + 0.4 * motion_part)))
