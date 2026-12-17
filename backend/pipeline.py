"""
PulseGuard - pipeline.py
What happens to ONE window from the ESP32 (or from REPLAY mode):

  1. parse JSON -> numpy arrays           (features.parse_window)
  2. compute the 6 Model 1 features       (features.extract_model1_features)
  3. clear rules first:
       - no PPG data at all          -> REPEAT_MEASUREMENT
       - ECG pads off (LO+/LO-)      -> REPOSITION_SENSOR (not ML)
  4. otherwise Model 1 (Decision Tree); if no model is trained yet, the
     rule baseline answers and the reply says source = "rule_baseline"
  5. heart rate over the last 12 s, logging, health-check progress
  6. build the reply for the ESP32
"""
from __future__ import annotations

import collections
import threading
import time

import numpy as np

from baseline import FINGER_IR_MIN, rule_based_predict, rule_quality_score
from features import Window, extract_model1_features, parse_window, segment_heart_rates, window_diagnostics

OLED_MESSAGES = {
    "ACCEPT_READING": "Reading OK",
    "KEEP_STILL": "Rest your hand",
    "REPOSITION_SENSOR": "Fix the sensor",
    "REPEAT_MEASUREMENT": "Measure again",
}


class LiveState:
    """Everything the dashboard needs to show 'now' (one device at a time)."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.recent: collections.deque[Window] = collections.deque(maxlen=cfg.LIVE_HR_WINDOWS)
        self.waves: collections.deque[dict] = collections.deque(maxlen=6)   # last 24 s for the charts
        self.latest: dict | None = None
        self.device: dict = {}
        self.history_quality: collections.deque[dict] = collections.deque(maxlen=60)
        self.replay = False
        self.counters = {"windows": 0, "buffered": 0, "rejected": 0, "seq_gaps": 0}
        self._last_seq: dict[str, int] = {}

    def note_seq(self, session_id: str, seq: int):
        last = self._last_seq.get(session_id)
        if last is not None and seq > last + 1:
            self.counters["seq_gaps"] += seq - last - 1
        self._last_seq[session_id] = max(seq, last or 0)


def process_window(payload: dict, app_ctx, replay: bool = False) -> dict:
    cfg, live = app_ctx.cfg, app_ctx.live
    t_start = time.perf_counter()
    received_at = time.time()
    w = parse_window(payload)
    diag = window_diagnostics(w)

    t_feat0 = time.perf_counter()
    feats = extract_model1_features(w) if diag["n_ppg"] > 0 else None
    feature_ms = (time.perf_counter() - t_feat0) * 1000

    t_inf0 = time.perf_counter()
    proba = {}
    m1 = app_ctx.model1
    if feats is None:
        prediction, source, msg = "REPEAT_MEASUREMENT", "rule", "No PPG data"
        quality = 0
    elif cfg.REQUIRE_ECG_LEADS and diag["leads_off_fraction"] > cfg.LEADS_OFF_MAX_FRACTION:
        prediction, source, msg = "REPOSITION_SENSOR", "rule", "Check ECG pads"
        quality = 0
    elif m1 is not None:
        prediction, proba = m1.predict(feats)
        source, msg = m1.source_label, OLED_MESSAGES.get(prediction, prediction)
        quality = int(round(100 * proba.get("ACCEPT_READING", 0.0)))
    else:
        prediction = rule_based_predict(feats)
        source, msg = "rule_baseline", OLED_MESSAGES.get(prediction, prediction)
        quality = rule_quality_score(feats)
    inference_ms = (time.perf_counter() - t_inf0) * 1000

    is_live = not replay and not payload.get("buffered")
    with live.lock:
        live.counters["windows"] += 1
        if payload.get("buffered"):
            live.counters["buffered"] += 1
        live.note_seq(w.session_id, w.seq)
        if is_live or replay:
            live.recent.append(w)
        rates = segment_heart_rates(list(live.recent))
        hr = rates["ecg_hr_bpm"] or rates["ppg_hr_bpm"]
        status = payload.get("status") or {}
        live.replay = replay
        live.device = {
            "session_id": w.session_id, "fw": payload.get("fw"), "sensors": payload.get("sensors"),
            "rssi": status.get("rssi"), "free_heap": status.get("heap"), "min_heap": status.get("min_heap"),
            "dropped_windows": status.get("dropped"), "rtt_ms": status.get("last_rtt_ms"),
            "uptime_s": round((status.get("uptime_ms") or 0) / 1000), "last_packet_at": received_at,
            "leads_off_fraction": diag["leads_off_fraction"], "finger_present": bool(feats and feats["ir_dc_level"] >= FINGER_IR_MIN),
            "buffered": bool(payload.get("buffered")),
        }
        acc_mag = (np.linalg.norm(w.acc_g, axis=1) if w.acc_g.size else np.array([])).tolist()
        live.waves.append({"seq": w.seq, "session_id": w.session_id, "ecg": w.ecg.tolist(), "ppg_ir": w.ppg_ir.tolist(),
                           "acc_mag": [round(v, 4) for v in acc_mag], "fs": w.fs, "replay": replay})
        latest = {
            "seq": w.seq, "prediction": prediction, "source": source, "quality": quality, "proba": proba,
            "hr_bpm": hr, "ppg_hr_bpm": rates["ppg_hr_bpm"], "ecg_hr_bpm": rates["ecg_hr_bpm"],
            "spo2_pct": rates["spo2_pct"], "features": feats, "diag": diag, "at": received_at,
            "timing_ms": {"features": round(feature_ms, 2), "inference": round(inference_ms, 3)},
        }
        if is_live or replay:
            live.latest = latest
            live.history_quality.append({"t": received_at, "quality": quality, "prediction": prediction, "hr": hr})

    # buttons from the ESP32 (Switch 1 = start, Switch 2 = reset)
    buttons = payload.get("buttons") or {}
    if is_live:
        if buttons.get("reset"):
            app_ctx.health.cancel()
        elif buttons.get("start"):
            app_ctx.health.start()
        app_ctx.health.on_window(w, prediction)

    app_ctx.recorder.add_window(payload, feats, received_at)

    total_ms = (time.perf_counter() - t_start) * 1000
    app_ctx.live_logger.log({
        "time": round(received_at, 3), "session_id": w.session_id, "seq": w.seq, "buffered": payload.get("buffered"),
        "replay": replay, "prediction": prediction, "source": source, "quality": quality,
        "hr_bpm": round(hr, 1) if hr else "", "feature_ms": round(feature_ms, 2), "inference_ms": round(inference_ms, 3),
        "total_ms": round(total_ms, 2), "esp32_rtt_ms": (payload.get("status") or {}).get("last_rtt_ms"),
        "esp32_free_heap": (payload.get("status") or {}).get("heap"), "esp32_min_heap": (payload.get("status") or {}).get("min_heap"),
        "rssi": (payload.get("status") or {}).get("rssi"), "dropped_windows": (payload.get("status") or {}).get("dropped"),
        "leads_off_fraction": round(diag["leads_off_fraction"], 3), **(feats or {}),
    })

    reply = {
        "session_id": w.session_id, "seq": w.seq,
        "status": "OK" if m1 is not None else "NO_MODEL",
        "prediction": prediction, "source": source, "oled_msg": msg[:20],
        "hr": round(hr, 1) if hr else None, "quality": quality,
        "processed_at": round(received_at, 3), "proc_ms": round(total_ms, 2),
    }
    reply.update(app_ctx.health.device_fields())
    return reply
