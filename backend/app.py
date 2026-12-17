"""
PulseGuard - app.py   (the laptop server)
-----------------------------------------------------------------
Run from the backend folder, inside the virtual environment:
    python app.py
Then open http://localhost:5000 on the laptop, or http://<laptop-IP>:5000
on a phone connected to the same Wi-Fi.

Endpoints for the ESP32:  GET /health   GET /status   POST /predict
Endpoints for the dashboard: /api/...  (see docs/communication_protocol.md)

Educational student prototype. NOT a medical device.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import logging
import socket
import sys
import time
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from data_logger import HealthStore, LiveLogger, RecordingManager, safe_id  # noqa: E402
from health_check import HealthCheckManager  # noqa: E402
from models import FeatureOrderError, load_all  # noqa: E402
from pipeline import LiveState, process_window  # noqa: E402
from replay import ReplayRunner, list_recordings  # noqa: E402
from report_pdf import build_report  # noqa: E402


def load_config():
    """Use config.py if it exists, otherwise config.example.py."""
    path = HERE / "config.py"
    if not path.exists():
        path = HERE / "config.example.py"
    spec = importlib.util.spec_from_file_location("pulseguard_config", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("pulseguard")


class AppContext:
    def __init__(self, cfg):
        self.cfg = cfg
        cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
        cfg.DATASET_RAW_DIR.mkdir(parents=True, exist_ok=True)
        self.model1, self.model2 = load_all(cfg.MODELS_DIR)
        self.live = LiveState(cfg)
        self.recorder = RecordingManager(cfg.DATASET_RAW_DIR)
        self.live_logger = LiveLogger(cfg.DATA_DIR)
        self.store = HealthStore(cfg.DATA_DIR)
        self.health = HealthCheckManager(cfg, self.store, lambda: self.model2)
        self.replay = ReplayRunner(cfg.DATASET_RAW_DIR, lambda p: process_window(p, self, replay=True))
        self.started_at = time.time()


def create_app(cfg=None) -> Flask:
    cfg = cfg or load_config()
    try:
        ctx = AppContext(cfg)
    except FeatureOrderError as e:
        log.error("REFUSING TO START: %s", e)
        raise SystemExit(1)

    app = Flask(__name__, template_folder=str(HERE / "templates"), static_folder=str(HERE / "static"))
    app.config["MAX_CONTENT_LENGTH"] = 256 * 1024       # one window is ~25 KB
    app.config["PG"] = ctx

    # ------------------------------------------------------------ ESP32
    @app.get("/health")
    def health():
        return jsonify({"ok": True, "service": "pulseguard", "time": time.time()})

    @app.get("/status")
    def status():
        return jsonify({
            "uptime_s": round(time.time() - ctx.started_at),
            "model1": ctx.model1.info() if ctx.model1 else None,
            "model2": ctx.model2.info() if ctx.model2 else None,
            "counters": ctx.live.counters,
            "device": ctx.live.device,
            "health_phase": ctx.health.status()["phase"],
            "recording": ctx.recorder.status(),
            "replay": ctx.replay.current,
        })

    @app.post("/predict")
    def predict():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            ctx.live.counters["rejected"] += 1
            return jsonify({"status": "ERROR", "error": "body must be JSON"}), 400
        if payload.get("test"):
            # Step 5 of the guide: a clearly labelled TEST reply, no ML.
            return jsonify({"session_id": payload.get("session_id", ""), "seq": payload.get("seq", 0),
                            "status": "TEST", "prediction": "TEST_ONLY", "source": "test",
                            "oled_msg": "Link OK (TEST)", "hr": None, "quality": -1,
                            "processed_at": round(time.time(), 3), "phase": "LIVE"})
        if not isinstance(payload.get("seq"), int) or not payload.get("session_id"):
            ctx.live.counters["rejected"] += 1
            return jsonify({"status": "ERROR", "error": "seq (int) and session_id are required"}), 400
        if ctx.replay.running:
            ctx.replay.stop()               # a real device always wins over replay
        try:
            reply = process_window(payload, ctx)
        except (ValueError, TypeError) as e:
            ctx.live.counters["rejected"] += 1
            log.warning("bad window seq=%s: %s", payload.get("seq"), e)
            return jsonify({"status": "ERROR", "error": str(e), "session_id": payload.get("session_id"),
                            "seq": payload.get("seq")}), 400
        return jsonify(reply)

    # ------------------------------------------------------------ dashboard
    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/live")
    def api_live():
        since = request.args.get("since", default=0, type=int)
        sid = request.args.get("sid", default="", type=str)
        live = ctx.live
        with live.lock:
            latest = dict(live.latest) if live.latest else None
            waves = [w for w in live.waves if w["session_id"] != sid or w["seq"] > since]
            device = dict(live.device)
            quality_hist = list(live.history_quality)
            replay = live.replay and ctx.replay.running
        stale = latest is None or time.time() - latest["at"] > cfg.STALE_AFTER_S
        return jsonify({
            "now": time.time(), "latest": latest, "stale": stale, "waves": waves, "device": device,
            "quality_history": quality_hist, "replay": replay, "replay_recording": ctx.replay.current,
            "health": ctx.health.status(), "recording": ctx.recorder.status(),
            "models": {"model1": bool(ctx.model1), "model2": bool(ctx.model2),
                       "model1_synthetic": bool(ctx.model1 and ctx.model1.synthetic),
                       "model2_synthetic": bool(ctx.model2 and ctx.model2.synthetic)},
            "counters": live.counters,
        })

    @app.post("/api/health/form")
    def api_health_form():
        form = request.get_json(silent=True) or {}
        try:
            form["user_id"] = safe_id(str(form.get("user_id", "")))
        except ValueError as e:
            return jsonify({"ok": False, "errors": [str(e)]}), 400
        errors = ctx.health.submit_form(form)
        if errors:
            return jsonify({"ok": False, "errors": errors}), 400
        return jsonify({"ok": True, "phase": "HEALTH_WAIT"})

    @app.post("/api/health/start")
    def api_health_start():
        return jsonify({"ok": ctx.health.start(), "phase": ctx.health.status()["phase"]})

    @app.post("/api/health/cancel")
    def api_health_cancel():
        ctx.health.cancel()
        return jsonify({"ok": True})

    @app.get("/api/health/status")
    def api_health_status():
        return jsonify(ctx.health.status())

    @app.get("/api/users")
    def api_users():
        return jsonify(ctx.store.users())

    @app.get("/api/history/<user_id>")
    def api_history(user_id):
        try:
            hist = ctx.store.history(user_id)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        for h in hist:
            h.pop("snippet", None)
        return jsonify(hist)

    @app.get("/api/report/<user_id>/<session_id>.pdf")
    def api_report(user_id, session_id):
        try:
            session = ctx.store.get(user_id, session_id)
            history = ctx.store.history(user_id)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        if not session:
            return jsonify({"error": "session not found"}), 404
        pdf = build_report(session, history)
        return Response(pdf, mimetype="application/pdf", headers={
            "Content-Disposition": f'attachment; filename="PulseGuard_{user_id}_{session_id}.pdf"'})

    # ------------------------------------------------------------ data collection
    @app.post("/api/record/start")
    def api_record_start():
        d = request.get_json(silent=True) or {}
        try:
            meta = ctx.recorder.start(str(d.get("participant_id", "")), str(d.get("protocol", "")),
                                      str(d.get("condition", "")), int(d.get("repetition", 1)), str(d.get("notes", "")))
        except (ValueError, RuntimeError) as e:
            return jsonify({"ok": False, "error": str(e)}), 400
        return jsonify({"ok": True, "recording": meta})

    @app.post("/api/record/stop")
    def api_record_stop():
        return jsonify({"ok": True, "recording": ctx.recorder.stop()})

    @app.get("/api/recordings")
    def api_recordings():
        return jsonify(list_recordings(cfg.DATASET_RAW_DIR))

    @app.post("/api/replay/start")
    def api_replay_start():
        d = request.get_json(silent=True) or {}
        try:
            ctx.replay.start(str(d.get("path", "")), cfg.WINDOW_SECONDS)
        except ValueError as e:
            return jsonify({"ok": False, "error": str(e)}), 400
        return jsonify({"ok": True})

    @app.post("/api/replay/stop")
    def api_replay_stop():
        ctx.replay.stop()
        return jsonify({"ok": True})

    # ------------------------------------------------------------ CSV export
    @app.get("/api/export/live_log.csv")
    def export_live():
        path = cfg.DATA_DIR / "live_log.csv"
        if not path.exists():
            return Response("no data yet\n", mimetype="text/plain")
        return Response(path.read_bytes(), mimetype="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="pulseguard_live_log.csv"'})

    @app.get("/api/export/history/<user_id>.csv")
    def export_history(user_id):
        try:
            hist = ctx.store.history(user_id)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        buf = io.StringIO()
        cols = ["date", "session_id", "ecg_hr_bpm", "ppg_hr_bpm", "rmssd_ms", "sdnn_ms", "spo2_pct", "rested", "quality"]
        w = csv.writer(buf)
        w.writerow(cols)
        for h in hist:
            m = h.get("measurements", {})
            w.writerow([h.get("date"), h.get("session_id")] + [m.get(c) for c in cols[2:]])
        return Response(buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="pulseguard_{user_id}_history.csv"'})

    return app


def local_ipv4_addresses() -> list[str]:
    try:
        return sorted({a for a in socket.gethostbyname_ex(socket.gethostname())[2] if not a.startswith("127.")})
    except OSError:
        return []


if __name__ == "__main__":
    cfg = load_config()
    app = create_app(cfg)
    ctx = app.config["PG"]
    print("=" * 64)
    print(" PulseGuard server  (educational prototype, NOT a medical device)")
    print(f" Model 1: {'loaded' if ctx.model1 else 'NOT TRAINED -> rule baseline answers'}"
          f"{' (SYNTHETIC!)' if ctx.model1 and ctx.model1.synthetic else ''}")
    print(f" Model 2: {'loaded' if ctx.model2 else 'NOT TRAINED'}"
          f"{' (SYNTHETIC!)' if ctx.model2 and ctx.model2.synthetic else ''}")
    for ip in local_ipv4_addresses():
        print(f" Dashboard / ESP32 address: http://{ip}:{cfg.PORT}   (put {ip} in secrets.h)")
    print(f" On this laptop: http://localhost:{cfg.PORT}")
    print("=" * 64)
    app.run(host=cfg.HOST, port=cfg.PORT, threaded=True, debug=False)
