"""Feature consistency tests (run: python -m pytest -q  from the PulseGuard folder).

These use SYNTHETIC windows only to check that the code behaves; they say
nothing about real accuracy.
"""
import json

import numpy as np

from features import (MODEL1_FEATURES, MODEL2_FEATURES, PPG_ONLY_FEATURES, extract_model1_features,
                      extract_model2_features, features_to_row, parse_window)
from synthetic import synthetic_window


def test_feature_order_is_fixed():
    # If this list changes, saved models become invalid: retrain them.
    assert MODEL1_FEATURES == ["ppg_ac_dc_ratio", "ir_dc_level", "peak_interval_cv", "ppg_snr_db",
                               "acc_mag_std_g", "gyro_energy_dps2"]
    assert PPG_ONLY_FEATURES == MODEL1_FEATURES[:4]
    assert MODEL2_FEATURES == ["ecg_hr_bpm", "sdnn_ms", "rmssd_ms"]


def test_same_window_same_features_after_json_round_trip():
    """Training reads windows.jsonl from disk; the server gets JSON over HTTP. Both must match."""
    rng = np.random.default_rng(0)
    payload = synthetic_window("ACCEPT_READING", 1, rng)
    direct = extract_model1_features(parse_window(payload))
    from_disk = extract_model1_features(parse_window(json.loads(json.dumps(payload))))
    assert list(direct) == MODEL1_FEATURES
    assert features_to_row(direct, MODEL1_FEATURES) == features_to_row(from_disk, MODEL1_FEATURES)


def test_features_are_finite_for_every_condition():
    rng = np.random.default_rng(1)
    for cond in ["ACCEPT_READING", "KEEP_STILL", "REPOSITION_SENSOR", "REPEAT_MEASUREMENT"]:
        f = extract_model1_features(parse_window(synthetic_window(cond, 1, rng)))
        assert all(np.isfinite(v) for v in f.values()), cond


def test_motion_features_react_to_motion():
    rng = np.random.default_rng(2)
    still = extract_model1_features(parse_window(synthetic_window("ACCEPT_READING", 1, rng)))
    moving = extract_model1_features(parse_window(synthetic_window("KEEP_STILL", 1, rng)))
    assert moving["acc_mag_std_g"] > still["acc_mag_std_g"]
    assert moving["gyro_energy_dps2"] > still["gyro_energy_dps2"]


def test_empty_window_does_not_crash():
    w = parse_window({"session_id": "x", "seq": 1})
    f = extract_model1_features(w)
    assert set(f) == set(MODEL1_FEATURES)


def test_hrv_on_synthetic_ecg_is_plausible():
    rng = np.random.default_rng(3)
    ws = [parse_window(synthetic_window("ACCEPT_READING", s, rng, hr=70, rmssd=40)) for s in range(1, 9)]
    out = extract_model2_features(ws)
    assert 60 < out["ecg_hr_bpm"] < 80
    assert out["rmssd_ms"] is not None and out["rmssd_ms"] > 0


def test_ecg_ignored_when_pads_off():
    rng = np.random.default_rng(7)
    good = [parse_window(synthetic_window("ACCEPT_READING", s, rng)) for s in range(1, 4)]
    assert extract_model2_features(good)["n_rr"] > 0
    off = []
    for s in range(1, 4):
        p = synthetic_window("ACCEPT_READING", s, rng)
        p["ecg_lo"] = "1" * len(p["ecg"])
        off.append(parse_window(p))
    assert extract_model2_features(off)["n_rr"] == 0          # no ECG values from loose pads
    from features import segment_heart_rates
    r = segment_heart_rates(off)
    assert r["ecg_hr_bpm"] is None and r["ppg_hr_bpm"] is not None   # PPG still works
