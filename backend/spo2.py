"""
PulseGuard - spo2.py
EXPERIMENTAL, UNCALIBRATED SpO2 estimate. Never used for a health claim.

How it works (ratio of ratios):
  R = (AC_red / DC_red) / (AC_ir / DC_ir)
  AC = size of the pulse wave, DC = steady light level.
  Oxygen-rich blood absorbs red and infrared light differently, so R
  changes with oxygen saturation.
We convert R with the straight line  SpO2 = 110 - 25 * R , a generic
approximation often used in hobby projects. A real pulse oximeter uses a
calibration curve measured on people for THAT exact device. We have no
such calibration, so this number can be several percent wrong.
"""
from __future__ import annotations

import numpy as np

from signal_processing import as_float_array, bandpass, lowpass

SPO2_A = 110.0
SPO2_B = 25.0


def ratio_of_ratios(red, ir, fs: float) -> float | None:
    red, ir = as_float_array(red), as_float_array(ir)
    if red.size < fs * 2 or ir.size != red.size:
        return None
    dc_red, dc_ir = np.mean(lowpass(red, fs, 0.5)), np.mean(lowpass(ir, fs, 0.5))
    if dc_red <= 0 or dc_ir <= 0:
        return None
    ac_red = np.std(bandpass(red, fs, 0.5, 4.0))
    ac_ir = np.std(bandpass(ir, fs, 0.5, 4.0))
    if ac_ir == 0:
        return None
    return float((ac_red / dc_red) / (ac_ir / dc_ir))


def spo2_estimate(red, ir, fs: float) -> float | None:
    """Uncalibrated SpO2 (%) or None if the value is outside 70-100 (then it is meaningless)."""
    r = ratio_of_ratios(red, ir, fs)
    if r is None:
        return None
    value = SPO2_A - SPO2_B * r
    if value < 70 or value > 100.5:
        return None
    return float(min(value, 100.0))
