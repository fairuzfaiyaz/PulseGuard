"""
PulseGuard - health_check.py
The step-by-step health check:

  IDLE --(form submitted on dashboard)--> HEALTH_WAIT
  HEALTH_WAIT --(Switch 1 on ESP32 or "Start" on dashboard)--> HEALTH_RUNNING
  HEALTH_RUNNING: only windows that Model 1 ACCEPTS count towards the
                  required time. Other windows pause the countdown and the
                  OLED shows what to fix.
  HEALTH_RUNNING --(enough good data)--> HEALTH_DONE  (results + advice)
  HEALTH_RUNNING --(too long / Switch 2)--> HEALTH_FAILED / IDLE

The ESP32 learns the phase from every /predict reply ("phase", "progress",
"remaining_s", "result").
"""
from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime

from features import Window, extract_model2_features, features_to_row, segment_heart_rates, MODEL2_FEATURES
from health_rules import evaluate, validate_form


class HealthCheckManager:
    def __init__(self, cfg, store, get_model2):
        self.cfg = cfg
        self.store = store
        self.get_model2 = get_model2
        self.lock = threading.Lock()
        self.reset()

    # ------------------------------------------------------------------
    def reset(self):
        self.phase = "IDLE"
        self.form: dict | None = None
        self.windows_good: list[Window] = []
        self.windows_seen = 0
        self.started_at: float | None = None
        self.result: dict | None = None
        self.error: str | None = None

    @property
    def required_windows(self) -> int:
        return max(1, int(round(self.cfg.HEALTH_CHECK_SECONDS / self.cfg.WINDOW_SECONDS)))

    def submit_form(self, form: dict) -> list[str]:
        errors = validate_form(form)
        if errors:
            return errors
        with self.lock:
            self.reset()
            self.form = form
            self.phase = "HEALTH_WAIT"
        return []

    def start(self) -> bool:
        with self.lock:
            if self.phase != "HEALTH_WAIT":
                return False
            self.phase = "HEALTH_RUNNING"
            self.started_at = time.time()
            self.windows_good, self.windows_seen = [], 0
            return True

    def cancel(self):
        with self.lock:
            self.reset()

    # ------------------------------------------------------------------
    def on_window(self, w: Window, prediction: str):
        """Called for every live (not buffered, not replayed) window."""
        finished = False
        with self.lock:
            if self.phase != "HEALTH_RUNNING":
                return
            self.windows_seen += 1
            if prediction == "ACCEPT_READING":
                self.windows_good.append(w)
            if len(self.windows_good) >= self.required_windows:
                finished = True
            elif time.time() - self.started_at > self.cfg.HEALTH_CHECK_MAX_SECONDS:
                self.phase = "HEALTH_FAILED"
                self.error = "Not enough good-quality data. Sit still, check the sensors and try again."
        if finished:
            self._finish()

    def _finish(self):
        with self.lock:
            good, form, seen = list(self.windows_good), dict(self.form or {}), self.windows_seen
        quality = int(round(100 * len(good) / max(1, seen)))
        rates = segment_heart_rates(good)
        hrv = extract_model2_features(good)
        rested = None
        m2 = self.get_model2()
        if m2 is not None and all(hrv.get(k) is not None for k in MODEL2_FEATURES):
            rested, _ = m2.predict({k: hrv[k] for k in MODEL2_FEATURES})
        meas = {
            "quality": quality,
            "ecg_hr_bpm": hrv.get("ecg_hr_bpm") or rates.get("ecg_hr_bpm"),
            "ppg_hr_bpm": rates.get("ppg_hr_bpm"),
            "sdnn_ms": hrv.get("sdnn_ms"),
            "rmssd_ms": hrv.get("rmssd_ms"),
            "n_rr": hrv.get("n_rr"),
            "spo2_pct": rates.get("spo2_pct"),
            "rested": rested,
            "model2_available": m2 is not None,
            "model2_synthetic": bool(m2.synthetic) if m2 else False,
            "good_windows": len(good),
            "windows_seen": seen,
        }
        user_id = form.get("user_id", "anonymous")
        history = self.store.history(user_id) if user_id else []
        advice = evaluate(form, meas, history)
        snippet = self._snippet(good)
        session = {
            "session_id": uuid.uuid4().hex[:12],
            "user_id": user_id,
            "date": datetime.now().isoformat(timespec="seconds"),
            "form": {k: v for k, v in form.items() if k != "user_id"},
            "measurements": meas,
            "advice": advice,
            "snippet": snippet,
            "synthetic": any(w.session_id.startswith("SYNTHETIC") for w in good),
        }
        self.store.save(user_id, session)
        with self.lock:
            self.result = session
            self.phase = "HEALTH_DONE"

    @staticmethod
    def _snippet(good: list[Window]) -> dict:
        """First ~8 s of good ECG and PPG for the report charts."""
        if not good:
            return {}
        ecg, ppg = [], []
        for w in good[:2]:
            ecg.extend(w.ecg.tolist())
            ppg.extend(w.ppg_ir.tolist())
        return {"ecg": ecg, "ppg_ir": ppg, "fs_ecg": good[0].fs["ecg"], "fs_ppg": good[0].fs["ppg"]}

    # ------------------------------------------------------------------
    def device_fields(self) -> dict:
        """The part of the /predict reply that drives the OLED."""
        with self.lock:
            phase = self.phase if self.phase != "IDLE" else "LIVE"
            out = {"phase": phase, "progress": 0, "remaining_s": 0, "result": None}
            if self.phase == "HEALTH_RUNNING":
                n = len(self.windows_good)
                out["progress"] = int(100 * n / self.required_windows)
                out["remaining_s"] = int((self.required_windows - n) * self.cfg.WINDOW_SECONDS)
            if self.phase == "HEALTH_DONE" and self.result:
                m = self.result["measurements"]
                hr = m.get("ecg_hr_bpm") or m.get("ppg_hr_bpm")
                out["result"] = {
                    "hr": round(hr, 1) if hr else None,
                    "spo2": round(m["spo2_pct"], 1) if m.get("spo2_pct") else None,
                    "rmssd": round(m["rmssd_ms"], 1) if m.get("rmssd_ms") else None,
                    "rested": m.get("rested") or "N/A",
                    "quality": m.get("quality"),
                }
            return out

    def status(self) -> dict:
        with self.lock:
            return {
                "phase": self.phase,
                "required_windows": self.required_windows,
                "good_windows": len(self.windows_good),
                "windows_seen": self.windows_seen,
                "error": self.error,
                "result": self.result,
                "has_form": self.form is not None,
            }
