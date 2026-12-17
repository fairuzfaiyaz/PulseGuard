"""
PulseGuard - tools/synthetic.py

!!!  SYNTHETIC: NOT A RESULT  !!!
Makes FAKE sensor windows with the same JSON format as the ESP32, ONLY to
check that the code runs (tests, notebook dry-run, dashboard without
hardware). Anything trained or measured on this data is meaningless and
must never appear in the report, slides or paper as a result.
Every synthetic window has session_id starting with "SYNTHETIC".
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

FS_ECG, FS_PPG, FS_IMU, WIN_S = 250, 100, 50, 4
ACC_LSB, GYRO_LSB = 8192.0, 65.5


def _beat_times(hr_bpm: float, rmssd_ms: float, rng, duration_s: float, t0: float) -> np.ndarray:
    times, t = [], t0 - rng.uniform(0, 60 / hr_bpm)
    while t < t0 + duration_s + 2:
        rr = 60.0 / hr_bpm + rng.normal(0, rmssd_ms / 1000 / np.sqrt(2))
        t += max(0.3, rr)
        times.append(t)
    return np.array(times)


def synthetic_window(condition: str, seq: int, rng: np.random.Generator, hr: float = 72, rmssd: float = 40,
                     session_id: str = "SYNTHETIC-0001", t0: float | None = None) -> dict:
    """One fake window for a condition: ACCEPT_READING, KEEP_STILL, REPOSITION_SENSOR,
    REPEAT_MEASUREMENT, RESTED or NOT_RESTED."""
    t0 = (seq - 1) * WIN_S if t0 is None else t0
    beats = _beat_times(hr, rmssd, rng, WIN_S, t0)
    te = t0 + np.arange(FS_ECG * WIN_S) / FS_ECG
    tp = t0 + np.arange(FS_PPG * WIN_S) / FS_PPG
    ti = np.arange(FS_IMU * WIN_S) / FS_IMU

    ecg = 2048 + rng.normal(0, 8, te.size)
    for b in beats:
        ecg += 700 * np.exp(-((te - b) ** 2) / (2 * 0.008 ** 2)) - 120 * np.exp(-((te - b - 0.03) ** 2) / (2 * 0.012 ** 2))
    pulse = np.zeros(tp.size)
    for b in beats:
        d = tp - b - 0.15
        pulse += np.where(d > 0, np.exp(-d / 0.18) * (1 - np.exp(-d / 0.04)), 0)
    dc_ir, dc_red = 120000.0, 95000.0
    ir = dc_ir - 1500 * pulse + rng.normal(0, 60, tp.size)
    red = dc_red - 900 * pulse + rng.normal(0, 60, tp.size)
    acc = np.tile([0.0, 0.0, 1.0], (ti.size, 1)) + rng.normal(0, 0.004, (ti.size, 3))
    gyro = rng.normal(0, 0.4, (ti.size, 3))
    lo = np.zeros(te.size, dtype=int)

    if condition == "KEEP_STILL":
        f = rng.uniform(1.5, 4.0)
        amp = rng.uniform(0.15, 0.5)
        acc += amp * np.sin(2 * np.pi * f * ti)[:, None] * rng.uniform(0.5, 1, 3)
        gyro += 60 * amp * np.sin(2 * np.pi * f * ti + 1)[:, None] * rng.uniform(0.5, 1, 3)
        art = np.interp(tp - t0, ti, np.sin(2 * np.pi * f * ti))
        ir += 4000 * amp * art
        red += 3000 * amp * art
    elif condition == "REPOSITION_SENSOR":
        scale = rng.uniform(0.05, 0.35)
        ir = ir * scale + rng.normal(0, 400, tp.size)
        red = red * scale + rng.normal(0, 400, tp.size)
    elif condition == "REPEAT_MEASUREMENT":
        on = (np.sin(2 * np.pi * rng.uniform(0.3, 0.8) * (tp - t0)) > 0).astype(float)
        ir = ir * (0.15 + 0.85 * on)
        red = red * (0.15 + 0.85 * on)
        if rng.random() < 0.5:                 # sometimes also an incomplete window
            keep = int(tp.size * rng.uniform(0.4, 0.8))
            ir, red = ir[:keep], red[:keep]

    imu = np.column_stack([acc * ACC_LSB, gyro * GYRO_LSB]).round().astype(int)
    return {
        "device": "SYNTHETIC", "fw": "synthetic", "session_id": session_id, "seq": int(seq),
        "t0_ms": int(t0 * 1000), "t_end_ms": int((t0 + WIN_S) * 1000), "buffered": False,
        "fs": {"ecg": FS_ECG, "ppg": FS_PPG, "imu": FS_IMU},
        "imu_scale": {"acc_lsb_per_g": ACC_LSB, "gyro_lsb_per_dps": GYRO_LSB},
        "sensors": {"max30102": True, "mpu6050": True, "oled": True},
        "status": {"heap": 0, "min_heap": 0, "rssi": 0, "dropped": 0, "last_rtt_ms": 0, "uptime_ms": 0, "ppg_lost": 0},
        "buttons": {"start": False, "reset": False},
        "ecg": np.clip(ecg, 0, 4095).round().astype(int).tolist(),
        "ecg_lo": "".join(str(v) for v in lo),
        "ppg_red": np.clip(red, 0, 262143).round().astype(int).tolist(),
        "ppg_ir": np.clip(ir, 0, 262143).round().astype(int).tolist(),
        "imu": imu.tolist(),
        "imu_t": (ti * 1000).round().astype(int).tolist(),
        "synthetic": True,
    }


def make_synthetic_dataset(out_dir: Path, n_participants: int = 6, windows_per_condition: int = 15, seed: int = 0):
    """Write a fake dataset with the same folder layout as real recordings."""
    rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    for p in range(1, n_participants + 1):
        pid = f"SYN{p:02d}"
        base_hr = rng.uniform(60, 80)
        for protocol, conds in (("M1", ["ACCEPT_READING", "KEEP_STILL", "REPOSITION_SENSOR", "REPEAT_MEASUREMENT"]),
                                ("M2", ["RESTED", "NOT_RESTED"])):
            for cond in conds:
                rec_id = f"{pid}_{protocol}_{cond}_r1_SYNTHETIC"
                folder = out_dir / pid / rec_id
                folder.mkdir(parents=True, exist_ok=True)
                n = windows_per_condition if protocol == "M1" else 2 * windows_per_condition
                hr = base_hr + (rng.uniform(20, 35) if cond == "NOT_RESTED" else 0)
                rmssd = rng.uniform(15, 25) if cond == "NOT_RESTED" else rng.uniform(35, 60)
                with (folder / "windows.jsonl").open("w", encoding="utf-8") as f:
                    for seq in range(1, n + 1):
                        w = synthetic_window(cond if protocol == "M1" else "ACCEPT_READING", seq, rng, hr=hr,
                                             rmssd=rmssd, session_id=f"SYNTHETIC-{pid}-{cond[:6]}")
                        f.write(json.dumps(w) + "\n")
                meta = {"recording_id": rec_id, "participant_id": pid, "protocol": protocol, "condition": cond,
                        "repetition": 1, "notes": "SYNTHETIC: NOT A RESULT", "started_at": None,
                        "stopped_at": None, "n_windows": n, "synthetic": True}
                (folder / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return out_dir


if __name__ == "__main__":
    import sys
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "ml" / "dataset" / "synthetic"
    make_synthetic_dataset(target)
    print(f"SYNTHETIC: NOT A RESULT -> written to {target}")
