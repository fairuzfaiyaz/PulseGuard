"""
PulseGuard - heart_rate.py
Heart rate from the PPG (MAX30102) and from the ECG (AD8232).

PPG: the MAX30102 measures reflected light. When the heart pumps, more
blood in the finger absorbs more light, so the RAW IR value goes DOWN at
each beat. We flip the filtered signal so each beat becomes a peak.

ECG: we find R-peaks (the tall spike of each beat) with a simplified
Pan-Tompkins method: band-pass 5-20 Hz -> slope (derivative) -> square ->
smooth over 150 ms -> find peaks at least 0.3 s apart.

All values are estimates from hobby-grade sensors, not medical measurements.
"""
from __future__ import annotations

import numpy as np
from scipy import signal

from signal_processing import as_float_array, bandpass, moving_average

MIN_IBI_S = 60.0 / 200.0   # 200 bpm upper limit
MAX_IBI_S = 60.0 / 35.0    # 35 bpm lower limit


def ppg_peaks(ir, fs: float) -> np.ndarray:
    """Indices of pulse peaks in a PPG (IR) signal."""
    x = as_float_array(ir)
    if x.size < fs * 2:
        return np.array([], dtype=int)
    filt = -bandpass(x, fs, 0.5, 4.0)          # minus = flip so beats are peaks
    if np.std(filt) == 0:
        return np.array([], dtype=int)
    peaks, _ = signal.find_peaks(filt, distance=int(MIN_IBI_S * fs), prominence=0.3 * np.std(filt))
    return peaks


def ecg_r_peaks(ecg, fs: float) -> np.ndarray:
    """Indices of R-peaks in an ECG signal (simplified Pan-Tompkins)."""
    x = as_float_array(ecg)
    if x.size < fs * 2:
        return np.array([], dtype=int)
    filt = bandpass(x, fs, 5.0, 20.0)
    if np.std(filt) == 0:
        return np.array([], dtype=int)
    deriv = np.gradient(filt)
    energy = moving_average(deriv ** 2, max(1, int(0.15 * fs)))
    threshold = 0.3 * np.percentile(energy, 99)
    cand, _ = signal.find_peaks(energy, height=threshold, distance=int(0.3 * fs))
    # Move each candidate to the largest |ECG| value within +-60 ms (the real R-peak).
    half = int(0.06 * fs)
    peaks = []
    for c in cand:
        lo, hi = max(0, c - half), min(x.size, c + half + 1)
        peaks.append(lo + int(np.argmax(np.abs(filt[lo:hi]))))
    return np.unique(np.array(peaks, dtype=int))


def intervals_s(peaks, fs: float) -> np.ndarray:
    """Beat-to-beat intervals in seconds, keeping only plausible ones."""
    p = np.asarray(peaks, dtype=float)
    if p.size < 2:
        return np.array([])
    ibi = np.diff(p) / fs
    return ibi[(ibi >= MIN_IBI_S) & (ibi <= MAX_IBI_S)]


def hr_from_peaks(peaks, fs: float, min_beats: int = 3) -> float | None:
    """Median heart rate (bpm) from peak positions, or None if too few beats."""
    ibi = intervals_s(peaks, fs)
    if ibi.size < min_beats - 1:
        return None
    return float(60.0 / np.median(ibi))


def ppg_heart_rate(ir, fs: float) -> float | None:
    return hr_from_peaks(ppg_peaks(ir, fs), fs)


def ecg_heart_rate(ecg, fs: float) -> float | None:
    return hr_from_peaks(ecg_r_peaks(ecg, fs), fs)
