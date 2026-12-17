"""
PulseGuard - config.example.py
Copy this file to  config.py  (same folder) and edit it if needed.
config.py is git-ignored. If config.py does not exist, app.py uses this file.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # the PulseGuard/ folder

HOST = "0.0.0.0"          # listen on every network card, so the ESP32 and your phone can connect
PORT = 5000               # must match SERVER_PORT in the ESP32 secrets.h

MODELS_DIR = ROOT / "ml" / "models"
DATASET_RAW_DIR = ROOT / "ml" / "dataset" / "raw"      # recordings for training (git-ignored)
DATA_DIR = ROOT / "backend" / "data"                   # live logs, health sessions (git-ignored)

WINDOW_SECONDS = 4
STALE_AFTER_S = 10                 # dashboard marks the result "stale" after this
REQUIRE_ECG_LEADS = False          # True = ECG pads off forces REPOSITION_SENSOR. False = PPG works without pads
LEADS_OFF_MAX_FRACTION = 0.6       # more than 60% of the 4 s window with a pad off = leads off

HEALTH_CHECK_SECONDS = 60          # good (ACCEPT) data needed for one health check (1-2 minutes is fine)
HEALTH_CHECK_MAX_SECONDS = 180     # give up after this long -> HEALTH_FAILED
LIVE_HR_WINDOWS = 3                # heart rate on the live screen uses the last 3 windows (12 s)
