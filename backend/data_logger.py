"""
PulseGuard - data_logger.py
Saves data to disk:
  * Recordings for training (ml/dataset/raw/<participant>/<recording_id>/):
      meta.json      - participant ID, condition label, protocol, times
      windows.jsonl  - every window exactly as received (lossless, used by the notebook)
      ecg.csv, ppg.csv, imu.csv, windows.csv - the same data as CSV (easy to open in Excel)
  * Live log (backend/data/live_log.csv): one row per window with features,
    prediction and timings (for the latency and evaluation tables).
  * Health sessions (backend/data/users/<user_id>/sessions.jsonl).

No names are ever stored: only anonymous IDs such as P01 or U07.
"""
from __future__ import annotations

import csv
import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path

_ID_OK = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def safe_id(value: str) -> str:
    """Allow only short IDs made of letters, digits, _ and - (no paths, no names with spaces)."""
    if not value or not _ID_OK.match(value):
        raise ValueError("IDs may contain only letters, digits, '_' and '-' (max 32). Use codes like P01, not names.")
    return value


def _append_csv(path: Path, header: list[str], rows: list[list]):
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerows(rows)


class RecordingManager:
    """Start/stop labelled recordings from the dashboard (Data collection page)."""

    PROTOCOLS = {
        "M1": ["ACCEPT_READING", "KEEP_STILL", "REPOSITION_SENSOR", "REPEAT_MEASUREMENT"],
        "M2": ["RESTED", "NOT_RESTED"],
    }

    def __init__(self, raw_dir: Path):
        self.raw_dir = raw_dir
        self.lock = threading.Lock()
        self.active: dict | None = None

    def start(self, participant_id: str, protocol: str, condition: str, repetition: int, notes: str = "") -> dict:
        participant_id = safe_id(participant_id)
        if protocol not in self.PROTOCOLS or condition not in self.PROTOCOLS[protocol]:
            raise ValueError(f"Unknown protocol/condition: {protocol}/{condition}")
        with self.lock:
            if self.active:
                raise RuntimeError("A recording is already running. Stop it first.")
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            rec_id = f"{participant_id}_{protocol}_{condition}_r{int(repetition)}_{stamp}"
            folder = self.raw_dir / participant_id / rec_id
            folder.mkdir(parents=True, exist_ok=True)
            meta = {
                "recording_id": rec_id, "participant_id": participant_id, "protocol": protocol,
                "condition": condition, "repetition": int(repetition), "notes": notes[:200],
                "started_at": datetime.now().isoformat(timespec="seconds"), "stopped_at": None,
                "n_windows": 0, "synthetic": False,
            }
            (folder / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
            self.active = {"folder": folder, "meta": meta, "started": time.time()}
            return meta

    def stop(self) -> dict | None:
        with self.lock:
            if not self.active:
                return None
            meta = self.active["meta"]
            meta["stopped_at"] = datetime.now().isoformat(timespec="seconds")
            (self.active["folder"] / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
            self.active = None
            return meta

    def status(self) -> dict | None:
        with self.lock:
            if not self.active:
                return None
            m = dict(self.active["meta"])
            m["elapsed_s"] = round(time.time() - self.active["started"], 1)
            return m

    def add_window(self, payload: dict, features: dict | None, received_at: float):
        """Save one window if a recording is running (called for every window from the ESP32)."""
        with self.lock:
            if not self.active or payload.get("replay"):
                return
            folder, meta = self.active["folder"], self.active["meta"]
            meta["n_windows"] += 1
            rec = dict(payload)
            rec["server_received_at"] = received_at
            with (folder / "windows.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            seq = payload.get("seq")
            ecg, lo = payload.get("ecg") or [], payload.get("ecg_lo") or ""
            _append_csv(folder / "ecg.csv", ["seq", "i", "ecg_adc", "leads_off"],
                        [[seq, i, v, int(lo[i]) if i < len(lo) else ""] for i, v in enumerate(ecg)])
            red, ir = payload.get("ppg_red") or [], payload.get("ppg_ir") or []
            _append_csv(folder / "ppg.csv", ["seq", "i", "red", "ir"],
                        [[seq, i, r, x] for i, (r, x) in enumerate(zip(red, ir))])
            imu, imu_t = payload.get("imu") or [], payload.get("imu_t") or []
            _append_csv(folder / "imu.csv", ["seq", "i", "t_ms", "ax", "ay", "az", "gx", "gy", "gz"],
                        [[seq, i, imu_t[i] if i < len(imu_t) else ""] + list(row) for i, row in enumerate(imu)])
            frow = [features.get(k) for k in sorted(features)] if features else []
            _append_csv(folder / "windows.csv",
                        ["seq", "participant_id", "condition", "n_ecg", "n_ppg", "n_imu", "buffered"] + (sorted(features) if features else []),
                        [[seq, meta["participant_id"], meta["condition"], len(ecg), len(ir), len(imu), payload.get("buffered")] + frow])
            (folder / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


class LiveLogger:
    HEADER = ["time", "session_id", "seq", "buffered", "replay", "prediction", "source", "quality", "hr_bpm",
              "feature_ms", "inference_ms", "total_ms", "esp32_rtt_ms", "esp32_free_heap", "esp32_min_heap",
              "rssi", "dropped_windows", "leads_off_fraction",
              "ppg_ac_dc_ratio", "ir_dc_level", "peak_interval_cv", "ppg_snr_db", "acc_mag_std_g", "gyro_energy_dps2"]

    def __init__(self, data_dir: Path):
        self.path = data_dir / "live_log.csv"
        self.lock = threading.Lock()

    def log(self, row: dict):
        with self.lock:
            _append_csv(self.path, self.HEADER, [[row.get(k, "") for k in self.HEADER]])


class HealthStore:
    """Health-check sessions per anonymous user ID (backend/data/users/<id>/sessions.jsonl)."""

    def __init__(self, data_dir: Path):
        self.dir = data_dir / "users"
        self.lock = threading.Lock()

    def save(self, user_id: str, session: dict):
        user_id = safe_id(user_id)
        with self.lock:
            folder = self.dir / user_id
            folder.mkdir(parents=True, exist_ok=True)
            with (folder / "sessions.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(session) + "\n")

    def history(self, user_id: str) -> list[dict]:
        user_id = safe_id(user_id)
        path = self.dir / user_id / "sessions.jsonl"
        if not path.exists():
            return []
        out = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
        return out

    def get(self, user_id: str, session_id: str) -> dict | None:
        return next((s for s in self.history(user_id) if s.get("session_id") == session_id), None)

    def users(self) -> list[str]:
        if not self.dir.exists():
            return []
        return sorted(p.name for p in self.dir.iterdir() if p.is_dir())
