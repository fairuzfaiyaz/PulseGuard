"""
PulseGuard - hrv.py
Heart-rate variability (HRV) from ECG R-peaks.

  * RR interval: time between two R-peaks (ms).
  * SDNN: standard deviation of the RR intervals (overall variability).
  * RMSSD: root mean square of the differences between NEIGHBOURING RR
    intervals (beat-to-beat variability). It is usually higher when a
    person is relaxed and lower after exercise or stress.

Our recordings are only 30-60 s long ("ultra-short-term" HRV), so values
are rough and are compared only within this project, never with clinical norms.
"""
from __future__ import annotations

import numpy as np

from heart_rate import ecg_r_peaks


def rr_intervals_ms(peaks, fs: float) -> np.ndarray:
    p = np.asarray(peaks, dtype=float)
    if p.size < 2:
        return np.array([])
    return np.diff(p) / fs * 1000.0


def clean_rr(rr_ms) -> np.ndarray:
    """Mark implausible RR intervals as NaN (keeps positions, so neighbours stay neighbours).

    Removes intervals outside 300-2000 ms and those that differ more than 20%
    from the median (usually a missed or extra beat).
    """
    rr = np.asarray(rr_ms, dtype=float).copy()
    if rr.size == 0:
        return rr
    rr[(rr < 300) | (rr > 2000)] = np.nan
    med = np.nanmedian(rr) if np.any(~np.isnan(rr)) else np.nan
    if not np.isnan(med):
        rr[np.abs(rr - med) > 0.2 * med] = np.nan
    return rr


def hrv_from_segments(ecg_segments, fs: float) -> dict:
    """HR, SDNN and RMSSD from one or more ECG pieces.

    Each piece is analysed on its own and only intervals INSIDE a piece are
    used, so a gap between two pieces never creates a fake RR interval.
    """
    all_rr, successive_diffs = [], []
    for seg in ecg_segments:
        rr = clean_rr(rr_intervals_ms(ecg_r_peaks(seg, fs), fs))
        valid = rr[~np.isnan(rr)]
        all_rr.extend(valid.tolist())
        d = np.diff(rr)                      # NaN where a neighbour was removed
        successive_diffs.extend(d[~np.isnan(d)].tolist())
    all_rr = np.array(all_rr)
    out = {"n_rr": int(all_rr.size), "ecg_hr_bpm": None, "sdnn_ms": None, "rmssd_ms": None}
    if all_rr.size >= 5:
        out["ecg_hr_bpm"] = float(60000.0 / np.mean(all_rr))
        out["sdnn_ms"] = float(np.std(all_rr, ddof=1))
    if len(successive_diffs) >= 4:
        out["rmssd_ms"] = float(np.sqrt(np.mean(np.square(successive_diffs))))
    return out
