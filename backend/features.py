"""
PulseGuard - features.py
THE ONE shared feature-extraction module.

The notebook (training), the live server and the dashboard all call the
functions in this file, so a feature is computed in exactly the same way,
and in the same ORDER, during training and during live use.
If you change a feature here, you MUST retrain the models: the server
refuses to start when the saved feature list differs from the lists below.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import signal

from heart_rate import ppg_heart_rate, ppg_peaks, ecg_heart_rate
from hrv import hrv_from_segments
from signal_processing import as_float_array, bandpass, lowpass
from spo2 import spo2_estimate

# ----------------------------------------------------------------------
# Feature lists (ORDER MATTERS)
# ----------------------------------------------------------------------
MODEL1_FEATURES = [
    "ppg_ac_dc_ratio",    # pulse size / light level: too small = poor contact, huge = finger moving on/off
    "ir_dc_level",        # average IR light (counts): low = no finger or light leak
    "peak_interval_cv",   # how irregular the beat-to-beat intervals are (0 = perfectly regular)
    "ppg_snr_db",         # pulse-band power vs. everything else (dB): low = noisy signal
    "acc_mag_std_g",      # how much the hand moves (standard deviation of acceleration, in g)
    "gyro_energy_dps2",   # how much the hand rotates (mean squared angular speed, (deg/s)^2)
]
PPG_ONLY_FEATURES = MODEL1_FEATURES[:4]      # baseline (b): PPG features only
MODEL2_FEATURES = ["ecg_hr_bpm", "sdnn_ms", "rmssd_ms"]

MODEL1_CLASSES = ["ACCEPT_READING", "KEEP_STILL", "REPOSITION_SENSOR", "REPEAT_MEASUREMENT"]
MODEL2_CLASSES = ["RESTED", "NOT_RESTED"]

DEFAULT_FS = {"ecg": 250.0, "ppg": 100.0, "imu": 50.0}
DEFAULT_IMU_SCALE = {"acc_lsb_per_g": 8192.0, "gyro_lsb_per_dps": 65.5}


@dataclass
class Window:
    """One 4-second window, converted to numpy arrays."""
    session_id: str
    seq: int
    fs: dict
    ecg: np.ndarray
    ecg_lo: np.ndarray          # 0 = pads OK, >0 = a pad is off
    ppg_red: np.ndarray
    ppg_ir: np.ndarray
    acc_g: np.ndarray           # shape (n, 3), in g
    gyro_dps: np.ndarray        # shape (n, 3), in deg/s
    imu_t_ms: np.ndarray
    meta: dict = field(default_factory=dict)

    @property
    def leads_off_fraction(self) -> float:
        return float(np.mean(self.ecg_lo > 0)) if self.ecg_lo.size else 1.0


def parse_window(payload: dict) -> Window:
    """Turn the JSON sent by the ESP32 (docs/communication_protocol.md) into a Window."""
    fs = {**DEFAULT_FS, **(payload.get("fs") or {})}
    fs = {k: float(v) for k, v in fs.items()}
    scale = {**DEFAULT_IMU_SCALE, **(payload.get("imu_scale") or {})}
    imu = np.asarray(payload.get("imu") or [], dtype=float).reshape(-1, 6) if payload.get("imu") else np.zeros((0, 6))
    lo_raw = payload.get("ecg_lo", "")
    if isinstance(lo_raw, str):
        lo = np.array([int(c) for c in lo_raw if c.isdigit()], dtype=int)
    else:
        lo = np.asarray(lo_raw, dtype=int)
    return Window(
        session_id=str(payload.get("session_id", "")),
        seq=int(payload.get("seq", 0)),
        fs=fs,
        ecg=as_float_array(payload.get("ecg") or []),
        ecg_lo=lo,
        ppg_red=as_float_array(payload.get("ppg_red") or []),
        ppg_ir=as_float_array(payload.get("ppg_ir") or []),
        acc_g=imu[:, 0:3] / scale["acc_lsb_per_g"],
        gyro_dps=imu[:, 3:6] / scale["gyro_lsb_per_dps"],
        imu_t_ms=as_float_array(payload.get("imu_t") or []),
        meta={k: payload.get(k) for k in ("t0_ms", "t_end_ms", "buffered", "status", "sensors", "buttons", "fw")},
    )


# ----------------------------------------------------------------------
# Model 1 features (signal quality) - one 4 s window
# ----------------------------------------------------------------------
def ppg_ac_dc_ratio(ir, fs) -> float:
    ir = as_float_array(ir)
    if ir.size < fs:
        return 0.0
    dc = float(np.mean(lowpass(ir, fs, 0.5)))
    if dc <= 0:
        return 0.0
    ac = bandpass(ir, fs, 0.5, 4.0)
    return float((np.percentile(ac, 95) - np.percentile(ac, 5)) / dc)


def peak_interval_cv(ir, fs) -> float:
    """Coefficient of variation of peak-to-peak intervals. 1.0 if fewer than 3 peaks."""
    peaks = ppg_peaks(ir, fs)
    if peaks.size < 3:
        return 1.0
    ibi = np.diff(peaks) / fs
    return float(np.std(ibi) / np.mean(ibi))


def ppg_snr_db(ir, fs) -> float:
    """Power near the pulse frequency (+ its 2nd harmonic) vs. the rest of 0.5-8 Hz, in dB.

    One Welch spectrum with fine (0.05 Hz) frequency steps is used for both parts.
    """
    ir = as_float_array(ir)
    if ir.size < fs * 2:
        return -20.0
    f, pxx = signal.welch(ir - np.mean(ir), fs=fs, nperseg=ir.size, nfft=max(2048, ir.size))
    band = (f >= 0.5) & (f <= min(8.0, fs / 2 - 0.1))
    search = (f >= 0.7) & (f <= 3.5)
    if not np.any(search) or np.sum(pxx[band]) <= 0:
        return -20.0
    f0 = f[search][np.argmax(pxx[search])]
    near = band & ((np.abs(f - f0) <= 0.2) | (np.abs(f - 2 * f0) <= 0.2))
    sig = float(np.sum(pxx[near]))
    noise = float(np.sum(pxx[band & ~near]))
    if sig <= 0:
        return -20.0
    return float(np.clip(10 * np.log10(sig / max(noise, 1e-12)), -20.0, 40.0))


def acc_mag_std_g(acc_g) -> float:
    a = np.asarray(acc_g, dtype=float)
    if a.shape[0] < 5:
        return 0.0
    return float(np.std(np.linalg.norm(a, axis=1)))


def gyro_energy_dps2(gyro_dps) -> float:
    g = np.asarray(gyro_dps, dtype=float)
    if g.shape[0] < 5:
        return 0.0
    g = g - np.mean(g, axis=0)          # remove the gyro's constant offset (bias)
    return float(np.mean(np.sum(g ** 2, axis=1)))


def extract_model1_features(w: Window) -> dict:
    """Return the Model 1 features as an ORDERED dict (same order as MODEL1_FEATURES)."""
    fs = w.fs["ppg"]
    values = {
        "ppg_ac_dc_ratio": ppg_ac_dc_ratio(w.ppg_ir, fs),
        "ir_dc_level": float(np.mean(w.ppg_ir)) if w.ppg_ir.size else 0.0,
        "peak_interval_cv": peak_interval_cv(w.ppg_ir, fs),
        "ppg_snr_db": ppg_snr_db(w.ppg_ir, fs),
        "acc_mag_std_g": acc_mag_std_g(w.acc_g),
        "gyro_energy_dps2": gyro_energy_dps2(w.gyro_dps),
    }
    return {name: values[name] for name in MODEL1_FEATURES}


def features_to_row(features: dict, names: list[str]) -> list[float]:
    """Order a feature dict into a list for scikit-learn (raises KeyError if one is missing)."""
    return [float(features[n]) for n in names]


def window_diagnostics(w: Window) -> dict:
    """Extra values for the dashboard and logs (NOT model inputs)."""
    expected_ppg = w.fs["ppg"] * 4
    return {
        "n_ecg": int(w.ecg.size),
        "n_ppg": int(w.ppg_ir.size),
        "n_imu": int(w.acc_g.shape[0]),
        "ppg_complete": bool(w.ppg_ir.size >= 0.8 * expected_ppg),
        "leads_off_fraction": w.leads_off_fraction,
    }


# ----------------------------------------------------------------------
# Longer segments (several windows): HR, HRV, SpO2, Model 2 features
# ----------------------------------------------------------------------
def contiguous_runs(windows: list[Window]) -> list[list[Window]]:
    """Group windows with consecutive sequence numbers (no gaps inside a group)."""
    runs: list[list[Window]] = []
    for w in sorted(windows, key=lambda x: x.seq):
        if runs and w.seq == runs[-1][-1].seq + 1 and w.session_id == runs[-1][-1].session_id:
            runs[-1].append(w)
        else:
            runs.append([w])
    return runs


def concat(run: list[Window], attr: str) -> np.ndarray:
    parts = [getattr(w, attr) for w in run]
    return np.concatenate(parts) if parts else np.array([])


# Windows where the ECG pads were off for more than this share are left out of every
# ECG calculation (ECG HR, HRV, Model 2). PPG values still use them.
ECG_LEADS_OFF_LIMIT = 0.6


def ecg_ok_windows(windows: list[Window]) -> list[Window]:
    return [w for w in windows if w.leads_off_fraction <= ECG_LEADS_OFF_LIMIT]


def extract_model2_features(windows: list[Window]) -> dict:
    """ECG HR, SDNN and RMSSD over several windows (gaps handled by contiguous_runs)."""
    windows = ecg_ok_windows(windows)
    if not windows:
        return {"ecg_hr_bpm": None, "sdnn_ms": None, "rmssd_ms": None, "n_rr": 0}
    fs = windows[0].fs["ecg"]
    segments = [concat(run, "ecg") for run in contiguous_runs(windows)]
    return hrv_from_segments(segments, fs)


def segment_heart_rates(windows: list[Window]) -> dict:
    """PPG HR, ECG HR and SpO2 for a group of windows (used live and in the health check)."""
    if not windows:
        return {"ppg_hr_bpm": None, "ecg_hr_bpm": None, "spo2_pct": None}
    fs_p, fs_e = windows[0].fs["ppg"], windows[0].fs["ecg"]
    ppg_hrs, ecg_hrs, spo2s = [], [], []
    for run in contiguous_runs(windows):
        ir, red = concat(run, "ppg_ir"), concat(run, "ppg_red")
        h = ppg_heart_rate(ir, fs_p)
        if h is not None:
            ppg_hrs.append((h, ir.size))
        s = spo2_estimate(red, ir, fs_p)
        if s is not None:
            spo2s.append(s)
    for run in contiguous_runs(ecg_ok_windows(windows)):   # ECG only where the pads were on
        ecg = concat(run, "ecg")
        e = ecg_heart_rate(ecg, fs_e)
        if e is not None:
            ecg_hrs.append((e, ecg.size))

    def weighted(vals):
        if not vals:
            return None
        v, wts = np.array([a for a, _ in vals]), np.array([b for _, b in vals], dtype=float)
        return float(np.sum(v * wts) / np.sum(wts))

    return {
        "ppg_hr_bpm": weighted(ppg_hrs),
        "ecg_hr_bpm": weighted(ecg_hrs),
        "spo2_pct": float(np.median(spo2s)) if spo2s else None,
    }
