"""Shared test setup: make backend/ and tools/ importable, give each test a temp data folder."""
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tools"))


@pytest.fixture
def cfg(tmp_path):
    """A config like config.example.py but writing into a temporary folder."""
    c = types.SimpleNamespace(
        ROOT=ROOT, HOST="127.0.0.1", PORT=5000,
        MODELS_DIR=tmp_path / "models", DATASET_RAW_DIR=tmp_path / "raw", DATA_DIR=tmp_path / "data",
        WINDOW_SECONDS=4, STALE_AFTER_S=10, REQUIRE_ECG_LEADS=True, LEADS_OFF_MAX_FRACTION=0.2,
        HEALTH_CHECK_SECONDS=8, HEALTH_CHECK_MAX_SECONDS=180, LIVE_HR_WINDOWS=3,
    )
    c.MODELS_DIR.mkdir()
    return c
