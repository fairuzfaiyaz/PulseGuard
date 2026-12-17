"""Endpoint tests with Flask's test client (no network, SYNTHETIC windows only)."""
import numpy as np
import pytest

from synthetic import synthetic_window


@pytest.fixture
def client(cfg):
    from app import create_app
    app = create_app(cfg)
    return app.test_client()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.get_json()["ok"] is True


def test_test_reply_is_labelled(client):
    r = client.post("/predict", json={"test": True, "session_id": "commtest", "seq": 5})
    d = r.get_json()
    assert d["status"] == "TEST" and d["seq"] == 5


def test_bad_window_rejected(client):
    assert client.post("/predict", data="not json", content_type="application/json").status_code == 400
    assert client.post("/predict", json={"seq": "x"}).status_code == 400


def test_window_without_model_uses_labelled_rule_baseline(client):
    rng = np.random.default_rng(0)
    d = client.post("/predict", json=synthetic_window("KEEP_STILL", 1, rng, session_id="SYNTHETIC-t")).get_json()
    assert d["status"] == "NO_MODEL" and d["source"] == "rule_baseline"
    assert d["seq"] == 1 and d["session_id"] == "SYNTHETIC-t"
    assert d["prediction"] in ("ACCEPT_READING", "KEEP_STILL", "REPOSITION_SENSOR", "REPEAT_MEASUREMENT")


def test_leads_off_rule(client):
    rng = np.random.default_rng(1)
    p = synthetic_window("ACCEPT_READING", 1, rng)
    p["ecg_lo"] = "1" * len(p["ecg"])
    d = client.post("/predict", json=p).get_json()
    assert d["prediction"] == "REPOSITION_SENSOR" and d["source"] == "rule"


def test_full_health_check_and_pdf(client):
    rng = np.random.default_rng(2)
    form = {"user_id": "SYN01", "age": 25, "height_cm": 170, "weight_kg": 70, "sleep_hours": 6, "water_glasses": 5,
            "caffeine_drinks": 2, "smoking": "never", "exercise_min_week": 90, "stress_level": 4,
            "known_conditions": [], "symptoms": []}
    assert client.post("/api/health/form", json=form).get_json()["ok"]
    seq = 1
    p = synthetic_window("ACCEPT_READING", seq, rng, session_id="SYNTHETIC-h")
    p["buttons"] = {"start": True, "reset": False}          # "Switch 1"
    d = client.post("/predict", json=p).get_json()
    for _ in range(6):
        seq += 1
        d = client.post("/predict", json=synthetic_window("ACCEPT_READING", seq, rng, session_id="SYNTHETIC-h")).get_json()
        if d["phase"] == "HEALTH_DONE":
            break
    assert d["phase"] == "HEALTH_DONE" and d["result"]["hr"] is not None
    status = client.get("/api/health/status").get_json()
    sid = status["result"]["session_id"]
    pdf = client.get(f"/api/report/SYN01/{sid}.pdf")
    assert pdf.status_code == 200 and pdf.data[:4] == b"%PDF"
    assert client.get("/api/history/SYN01").get_json()[0]["session_id"] == sid


def test_feature_order_mismatch_refuses_to_start(cfg):
    import joblib
    from sklearn.tree import DecisionTreeClassifier
    m = DecisionTreeClassifier().fit([[0, 1], [1, 0]], ["A", "B"])
    joblib.dump({"model": m, "feature_names": ["wrong", "order"]}, cfg.MODELS_DIR / "model1_signal_quality.joblib")
    from app import create_app
    with pytest.raises(SystemExit):
        create_app(cfg)



def test_leads_off_does_not_block_ppg_by_default(cfg):
    cfg.REQUIRE_ECG_LEADS, cfg.LEADS_OFF_MAX_FRACTION = False, 0.6     # config.example.py defaults
    from app import create_app
    c = create_app(cfg).test_client()
    p = synthetic_window("ACCEPT_READING", 1, np.random.default_rng(1))
    p["ecg_lo"] = "1" * len(p["ecg"])
    d = c.post("/predict", json=p).get_json()
    assert d["source"] != "rule" or d["prediction"] != "REPOSITION_SENSOR"
