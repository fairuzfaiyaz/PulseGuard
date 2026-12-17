"""
PulseGuard - replay.py
REPLAY mode: plays back one of YOUR OWN recorded sessions (windows.jsonl)
through the normal pipeline, one window every 4 s, as a demo backup.
The dashboard shows a large "REPLAY" label the whole time.
Replayed windows are never saved as new recordings and never start a health check.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path


def list_recordings(raw_dir: Path) -> list[dict]:
    out = []
    for meta_path in sorted(raw_dir.glob("*/*/meta.json")):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        win = meta_path.parent / "windows.jsonl"
        if win.exists():
            meta["path"] = str(meta_path.parent.relative_to(raw_dir)).replace("\\", "/")
            out.append(meta)
    return out


class ReplayRunner:
    def __init__(self, raw_dir: Path, process_fn):
        self.raw_dir = raw_dir
        self.process_fn = process_fn
        self.thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.current: str | None = None

    def start(self, rel_path: str, window_s: float = 4.0):
        folder = (self.raw_dir / rel_path).resolve()
        if self.raw_dir.resolve() not in folder.parents or not (folder / "windows.jsonl").exists():
            raise ValueError("Unknown recording")
        self.stop()
        self.stop_event.clear()
        self.current = rel_path

        def run():
            lines = (folder / "windows.jsonl").read_text(encoding="utf-8").splitlines()
            for line in lines:
                if self.stop_event.is_set():
                    break
                payload = json.loads(line)
                payload["replay"] = True
                payload["buffered"] = False
                payload["session_id"] = "REPLAY-" + str(payload.get("session_id", ""))[:8]
                payload["buttons"] = {}
                self.process_fn(payload)
                self.stop_event.wait(window_s)
            self.current = None

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1)
        self.current = None

    @property
    def running(self) -> bool:
        return bool(self.thread and self.thread.is_alive() and not self.stop_event.is_set())
