"""
PulseGuard - tools/fake_esp32.py

!!!  SYNTHETIC: NOT A RESULT  !!!
Pretends to be the ESP32 and sends SYNTHETIC windows to the server, so you
can test the server and dashboard before the hardware works. The dashboard
shows a purple "SYNTHETIC TEST DATA" banner while this runs.

Usage (server already running in another PowerShell window):
    python tools\\fake_esp32.py                      # cycles through all 4 conditions
    python tools\\fake_esp32.py --condition KEEP_STILL
    python tools\\fake_esp32.py --press-start-after 3   # also "presses Switch 1" once
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from synthetic import synthetic_window  # noqa: E402

CONDS = ["ACCEPT_READING", "KEEP_STILL", "REPOSITION_SENSOR", "REPEAT_MEASUREMENT"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:5000/predict")
    ap.add_argument("--condition", choices=CONDS)
    ap.add_argument("--windows", type=int, default=1000)
    ap.add_argument("--interval", type=float, default=4.0)
    ap.add_argument("--press-start-after", type=int, default=0)
    args = ap.parse_args()
    rng = np.random.default_rng()
    session = "SYNTHETIC-" + format(rng.integers(0, 2**31), "08x")
    print("SYNTHETIC: NOT A RESULT - fake ESP32 session", session)
    for seq in range(1, args.windows + 1):
        cond = args.condition or CONDS[(seq // 4) % 4]
        payload = synthetic_window(cond, seq, rng, hr=72, rmssd=40, session_id=session)
        if args.press_start_after and seq == args.press_start_after:
            payload["buttons"] = {"start": True, "reset": False}
        req = urllib.request.Request(args.url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                reply = json.loads(r.read())
            print(f"seq {seq:4d} sent {cond:19s} -> {reply.get('prediction'):19s} "
                  f"src={reply.get('source')} phase={reply.get('phase')} rtt={1000 * (time.time() - t0):.0f} ms")
        except OSError as e:
            print(f"seq {seq}: server not reachable ({e})")
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
