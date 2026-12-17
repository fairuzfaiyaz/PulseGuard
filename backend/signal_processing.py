"""
PulseGuard - signal_processing.py
Basic filters used by every other module (heart rate, HRV, SpO2, features).

Words used here:
  * band-pass filter: keeps only the frequencies between `low` and `high`
    (for a pulse: about 0.5-4 Hz = 30-240 beats per minute) and removes slow
    drift (breathing, finger pressure) and fast noise.
  * zero-phase (filtfilt): the filter runs forwards and backwards, so the
    peaks do not move in time. Important for heart-beat timing.
"""
from __future__ import annotations

import numpy as np
from scipy import signal


def as_float_array(x) -> np.ndarray:
    """Convert a list/array to a 1-D float numpy array."""
    return np.asarray(x, dtype=float).ravel()


def bandpass(x, fs: float, low: float, high: float, order: int = 3) -> np.ndarray:
    """Zero-phase Butterworth band-pass filter.

    Returns an array of zeros if the signal is too short to filter safely.
    """
    x = as_float_array(x)
    if x.size < 3 * (2 * order + 1) or fs <= 0:
        return np.zeros_like(x)
    nyq = fs / 2.0
    high = min(high, 0.95 * nyq)
    sos = signal.butter(order, [low / nyq, high / nyq], btype="bandpass", output="sos")
    padlen = min(3 * (2 * order + 1) * 2, x.size - 1)
    return signal.sosfiltfilt(sos, x - np.mean(x), padlen=padlen)


def lowpass(x, fs: float, cutoff: float, order: int = 2) -> np.ndarray:
    """Zero-phase Butterworth low-pass filter (used for the DC level)."""
    x = as_float_array(x)
    if x.size < 3 * (2 * order + 1) or fs <= 0:
        return x.copy()
    sos = signal.butter(order, cutoff / (fs / 2.0), btype="lowpass", output="sos")
    padlen = min(3 * (2 * order + 1) * 2, x.size - 1)
    return signal.sosfiltfilt(sos, x, padlen=padlen)


def moving_average(x, n: int) -> np.ndarray:
    """Simple moving average with a window of n samples (same length output)."""
    x = as_float_array(x)
    if n <= 1 or x.size == 0:
        return x.copy()
    kernel = np.ones(n) / n
    return np.convolve(x, kernel, mode="same")


def band_power(x, fs: float, f_low: float, f_high: float) -> float:
    """Signal power between two frequencies (Welch method)."""
    x = as_float_array(x)
    if x.size < 16:
        return 0.0
    f, pxx = signal.welch(x - np.mean(x), fs=fs, nperseg=min(256, x.size))
    mask = (f >= f_low) & (f <= f_high)
    if not np.any(mask):
        return 0.0
    return float(np.trapezoid(pxx[mask], f[mask]))


def dominant_frequency(x, fs: float, f_low: float, f_high: float) -> float | None:
    """Frequency (Hz) with the most power inside [f_low, f_high], or None."""
    x = as_float_array(x)
    if x.size < 16:
        return None
    f, pxx = signal.welch(x - np.mean(x), fs=fs, nperseg=min(512, x.size), nfft=2048)
    mask = (f >= f_low) & (f <= f_high)
    if not np.any(mask) or np.all(pxx[mask] == 0):
        return None
    return float(f[mask][np.argmax(pxx[mask])])
