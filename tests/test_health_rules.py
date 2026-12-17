"""Tests for the transparent health rules."""
from health_rules import FIELD_USAGE, evaluate, validate_form

FORM = {"user_id": "U01", "age": 22, "height_cm": 170, "weight_kg": 65, "sleep_hours": 7.5, "water_glasses": 8,
        "caffeine_drinks": 1, "smoking": "never", "exercise_min_week": 200, "stress_level": 2,
        "known_conditions": [], "symptoms": []}
GOOD = {"quality": 90, "ecg_hr_bpm": 72, "ppg_hr_bpm": 73, "rmssd_ms": 45, "sdnn_ms": 50, "spo2_pct": 97, "rested": "RESTED"}


def test_every_form_field_is_used_by_a_rule():
    form_fields = set(FORM) - {"user_id"}
    assert form_fields == set(FIELD_USAGE)


def test_minors_are_rejected():
    assert validate_form({**FORM, "age": 17})


def test_emergency_symptom_shows_banner():
    out = evaluate({**FORM, "symptoms": ["chest_pain"]}, GOOD)
    assert out["emergency"] is not None
    assert "immediately" in out["emergency"]["title"]


def test_poor_quality_gives_no_sensor_advice():
    out = evaluate(FORM, {**GOOD, "quality": 30, "ecg_hr_bpm": 120})
    assert out["sensor_advice_allowed"] is False
    rules = {i["rule"] for i in out["items"]}
    assert "R02" in rules and not rules & {"R03", "R04", "R05", "R15", "R16"}


def test_combined_rule_replaces_single_rules():
    out = evaluate({**FORM, "sleep_hours": 5, "caffeine_drinks": 5}, {**GOOD, "ecg_hr_bpm": 108})
    rules = [i["rule"] for i in out["items"]]
    assert rules[0] == "R03" and out["items"][0]["priority"] == "Urgent"
    assert "R04" not in rules and "R07" not in rules and "R10" not in rules


def test_every_item_has_reason_and_source():
    out = evaluate({**FORM, "smoking": "current", "water_glasses": 2, "stress_level": 5, "sleep_hours": 5},
                   {**GOOD, "spo2_pct": 90})
    for item in out["items"]:
        assert item["why"] and item["source_url"].startswith("https://")
        assert item["priority"] in ("Urgent", "Important", "Tip")


def test_spo2_never_makes_a_claim():
    out = evaluate(FORM, {**GOOD, "spo2_pct": 88})
    item = next(i for i in out["items"] if i["rule"] == "R15")
    assert "NOT calibrated" in item["text"]
