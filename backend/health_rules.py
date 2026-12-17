"""
PulseGuard - health_rules.py
TRANSPARENT RULES that turn the health form + sensor results into
lifestyle advice. No machine learning here (Model 2 only supplies the
RESTED / NOT_RESTED input). Every rule is listed in docs/health_rules.md.

Rules of this file:
  * No diagnosis, no disease names as conclusions, no medicine advice.
  * Every advice item has: priority (Urgent / Important / Tip), a
    "why am I seeing this?" line naming the exact data, and a real source.
  * If the reading quality is poor, NO advice is based on sensor values.
  * Emergency symptoms -> "Seek medical help immediately" at the top,
    decided by a simple rule, never by ML.
  * Every form field is used by at least one rule (see FIELD_USAGE).

Educational prototype only. Not medical advice.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

# ----------------------------------------------------------------------
# Sources (each one was opened and checked on 16 Dec 2026)
# ----------------------------------------------------------------------
SOURCES = {
    "aha_hr": ("American Heart Association - All About Heart Rate",
               "https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse"),
    "cdc_sleep": ("CDC - Sleep: Facts and Stats (adults need at least 7 hours)",
                  "https://www.cdc.gov/sleep/data-research/facts-stats/adults-sleep-facts-and-stats.html"),
    "who_pa": ("WHO - Physical activity fact sheet",
               "https://www.who.int/news-room/fact-sheets/detail/physical-activity"),
    "fda_caffeine": ("U.S. FDA - Spilling the Beans: How Much Caffeine is Too Much?",
                     "https://www.fda.gov/consumers/consumer-updates/spilling-beans-how-much-caffeine-too-much"),
    "nhs_water": ("NHS - Water, drinks and hydration",
                  "https://www.nhs.uk/live-well/eat-well/food-guidelines-and-food-labels/water-drinks-nutrition/"),
    "who_tobacco": ("WHO - Tobacco fact sheet",
                    "https://www.who.int/news-room/fact-sheets/detail/tobacco"),
    "who_stress": ("WHO - Stress (questions and answers)",
                   "https://www.who.int/news-room/questions-and-answers/item/stress"),
    "who_bmi_asia": ("WHO Expert Consultation, Appropriate body-mass index for Asian populations, Lancet 2004;363(9403):157-163",
                     "https://doi.org/10.1016/S0140-6736(03)15268-3"),
    "fda_oximeter": ("U.S. FDA - FDA warns about limitations and accuracy of pulse oximeters",
                     "https://www.fda.gov/news-events/fda-brief/fda-brief-fda-warns-about-limitations-and-accuracy-pulse-oximeters"),
    "nhs_chest_pain": ("NHS - Chest pain", "https://www.nhs.uk/symptoms/chest-pain"),
    "nhs_breath": ("NHS - Shortness of breath", "https://www.nhs.uk/conditions/shortness-of-breath/"),
    "nhs_fainting": ("NHS - Fainting", "https://www.nhs.uk/conditions/fainting/"),
    "nhs_palpitations": ("NHS - Heart palpitations", "https://www.nhs.uk/conditions/heart-palpitations/"),
}

PRIORITY_ORDER = {"Urgent": 0, "Important": 1, "Tip": 2}

EMERGENCY_SYMPTOMS = {"chest_pain", "fainting", "severe_breathing_difficulty"}
OTHER_SYMPTOMS = {"palpitations", "dizziness"}
KNOWN_CONDITIONS = {"heart_condition", "breathing_condition", "diabetes", "high_blood_pressure", "pregnancy", "other"}

# Which rule uses each form field (checked by tests/test_health_rules.py)
FIELD_USAGE = {
    "age": "R00 adults-only check",
    "height_cm": "R06 BMI",
    "weight_kg": "R06 BMI",
    "sleep_hours": "R07 sleep, R03 combined",
    "water_glasses": "R09 hydration",
    "caffeine_drinks": "R10 caffeine, R03 combined",
    "smoking": "R11 smoking",
    "exercise_min_week": "R08 physical activity",
    "stress_level": "R12 stress, R07b sleep+stress",
    "known_conditions": "R13 known conditions, R06 BMI (pregnancy)",
    "symptoms": "R01 emergency, R14 other symptoms",
}

RESTING_HR_LOW, RESTING_HR_HIGH = 60, 100          # AHA adult resting range
SLEEP_MIN_H = 7                                     # CDC adults
PA_MIN_PER_WEEK = 150                               # WHO adults
WATER_MIN_GLASSES = 6                               # NHS 6-8 cups/glasses
CAFFEINE_HIGH_DRINKS = 4                            # FDA: 400 mg ~ 2-3 12-oz coffees
STRESS_HIGH = 4                                     # on our 1-5 scale
SPO2_LOOKS_LOW = 94                                 # only triggers "check with a proper device"
MIN_QUALITY_FOR_SENSOR_ADVICE = 60                  # % of accepted windows


@dataclass
class Advice:
    rule: str
    priority: str
    title: str
    text: str
    why: str
    source_name: str
    source_url: str


def _adv(rule, priority, title, text, why, src_key) -> Advice:
    name, url = SOURCES[src_key]
    return Advice(rule, priority, title, text, why, name, url)


def validate_form(form: dict) -> list[str]:
    """Return a list of problems (empty list = form OK)."""
    errors = []
    try:
        age = int(form.get("age", 0))
        if age < 18:
            errors.append("PulseGuard is for adults (18+) only.")
        if age > 120:
            errors.append("Please enter a valid age.")
    except (TypeError, ValueError):
        errors.append("Age must be a number.")
    for key, lo, hi in [("height_cm", 100, 250), ("weight_kg", 25, 300), ("sleep_hours", 0, 24),
                        ("water_glasses", 0, 40), ("caffeine_drinks", 0, 30),
                        ("exercise_min_week", 0, 3000), ("stress_level", 1, 5)]:
        try:
            v = float(form.get(key))
            if not lo <= v <= hi:
                errors.append(f"{key} must be between {lo} and {hi}.")
        except (TypeError, ValueError):
            errors.append(f"{key} is missing or not a number.")
    if form.get("smoking") not in ("never", "former", "current"):
        errors.append("smoking must be never, former or current.")
    return errors


def bmi_value(height_cm: float, weight_kg: float) -> float:
    h = height_cm / 100.0
    return weight_kg / (h * h)


def evaluate(form: dict, meas: dict, history: list[dict] | None = None) -> dict:
    """Apply all rules.

    form : answers from the health form (see FIELD_USAGE)
    meas : {"quality": 0-100, "ecg_hr_bpm", "ppg_hr_bpm", "rmssd_ms", "sdnn_ms",
            "spo2_pct", "rested": "RESTED"/"NOT_RESTED"/None}
    history : earlier sessions of the same anonymous user (oldest first)
    """
    history = history or []
    items: list[Advice] = []
    symptoms = set(form.get("symptoms") or [])
    conditions = set(form.get("known_conditions") or [])
    emergency = None

    # R01 - emergency symptoms (rule, not ML) -------------------------------
    if symptoms & EMERGENCY_SYMPTOMS:
        named = ", ".join(sorted(s.replace("_", " ") for s in symptoms & EMERGENCY_SYMPTOMS))
        src = "nhs_chest_pain" if "chest_pain" in symptoms else ("nhs_breath" if "severe_breathing_difficulty" in symptoms else "nhs_fainting")
        emergency = asdict(_adv("R01", "Urgent", "Seek medical help immediately",
                                "Stop the measurement. Call your local emergency number (999 in Bangladesh) "
                                "or go to the nearest hospital emergency department now. PulseGuard cannot "
                                "check these symptoms.",
                                f"You reported: {named}.", src))

    # Measurement trust (Model 1 results over the health check) ------------
    quality = meas.get("quality")
    hr = meas.get("ecg_hr_bpm") or meas.get("ppg_hr_bpm")
    sensor_ok = quality is not None and quality >= MIN_QUALITY_FOR_SENSOR_ADVICE and hr is not None

    if not sensor_ok:
        items.append(_adv("R02", "Important", "Reading not reliable - please measure again",
                          "No advice is based on the sensor values this time. Sit still, check the finger "
                          "sensor and the ECG pads, then repeat the health check.",
                          f"Signal quality was {quality if quality is not None else 'unknown'}% "
                          f"(needs at least {MIN_QUALITY_FOR_SENSOR_ADVICE}%) or no heart rate could be measured.",
                          "aha_hr"))
    else:
        hr_txt = f"{hr:.0f} bpm"
        sleep = float(form.get("sleep_hours", 8))
        caffeine = float(form.get("caffeine_drinks", 0))
        # R03 combined: high resting HR + short sleep and/or high caffeine -----
        combined = hr > RESTING_HR_HIGH and (sleep < SLEEP_MIN_H or caffeine >= CAFFEINE_HIGH_DRINKS)
        if combined:
            reasons = [f"resting heart rate {hr_txt} (above {RESTING_HR_HIGH})"]
            if sleep < SLEEP_MIN_H:
                reasons.append(f"sleep {sleep:g} h (below {SLEEP_MIN_H} h)")
            if caffeine >= CAFFEINE_HIGH_DRINKS:
                reasons.append(f"{caffeine:g} caffeinated drinks per day")
            items.append(_adv("R03", "Urgent", "High resting heart rate together with lifestyle factors",
                              "Rest for 10 minutes without caffeine and measure again. If your resting heart "
                              "rate stays above 100 on repeated checks, talk to a doctor. Better sleep and less "
                              "caffeine are worth trying.",
                              "Combined: " + "; ".join(reasons) + ".", "aha_hr"))
        # R04 resting heart rate --------------------------------------------
        elif hr > RESTING_HR_HIGH:
            items.append(_adv("R04", "Important", "Resting heart rate above the usual range",
                              "Rest quietly and measure again. Exercise, emotions, heat and caffeine can raise it. "
                              "If it is often above 100 at rest, talk to a doctor.",
                              f"Measured resting heart rate {hr_txt}; usual adult range is {RESTING_HR_LOW}-{RESTING_HR_HIGH} bpm.",
                              "aha_hr"))
        elif hr < RESTING_HR_LOW:
            items.append(_adv("R04", "Tip", "Resting heart rate below 60",
                              "This is common in fit people. If you also feel dizzy, faint or very tired, talk to a doctor.",
                              f"Measured resting heart rate {hr_txt}.", "aha_hr"))
        else:
            items.append(_adv("R04", "Tip", "Resting heart rate in the usual range",
                              "Keep up your healthy habits.",
                              f"Measured resting heart rate {hr_txt} (usual range {RESTING_HR_LOW}-{RESTING_HR_HIGH} bpm).",
                              "aha_hr"))
        # R05 HRV + Model 2 ------------------------------------------------
        rested = meas.get("rested")
        rmssd = meas.get("rmssd_ms")
        if rested == "NOT_RESTED":
            items.append(_adv("R05", "Tip", "Your body did not look fully rested",
                              "Sit quietly for 5-10 minutes (no phone, slow breathing) and measure again. This is "
                              "normal right after activity, stress or caffeine.",
                              f"Model 2 said NOT_RESTED from ECG heart rate {hr_txt}"
                              + (f" and RMSSD {rmssd:.0f} ms." if rmssd is not None else "."), "aha_hr"))
        elif rested is None:
            items.append(_adv("R05", "Tip", "Rest state not available",
                              "The resting-state model is not trained yet or the HRV could not be measured.",
                              "Model 2 result missing.", "aha_hr"))
        # R15 SpO2 (experimental) ---------------------------------------------
        spo2 = meas.get("spo2_pct")
        if spo2 is not None and spo2 < SPO2_LOOKS_LOW:
            items.append(_adv("R15", "Tip", "Experimental SpO2 estimate looked low",
                              "This number is NOT calibrated and is often wrong. If you feel short of breath or "
                              "unwell, check with a proper medical pulse oximeter or a doctor.",
                              f"Uncalibrated estimate {spo2:.0f}%. Skin, cold fingers, movement and nail polish affect it.",
                              "fda_oximeter"))
        # R16 trend vs. last session -------------------------------------------
        prev = next((h for h in reversed(history) if h.get("measurements", {}).get("ecg_hr_bpm")), None)
        if prev:
            p_hr = prev["measurements"]["ecg_hr_bpm"]
            diff = hr - p_hr
            trend = "unchanged" if abs(diff) < 5 else ("lower (better)" if diff < 0 else "higher")
            items.append(_adv("R16", "Tip", f"Resting heart rate trend: {trend}",
                              "Compare readings taken at the same time of day, after the same rest.",
                              f"Now {hr_txt}, last session {p_hr:.0f} bpm ({prev.get('date', 'earlier')}).", "aha_hr"))

    # Form-only rules (always allowed, they do not use sensor values) -----------
    # R06 BMI
    if "pregnancy" not in conditions:
        b = bmi_value(float(form["height_cm"]), float(form["weight_kg"]))
        why = f"BMI {b:.1f} from height {float(form['height_cm']):g} cm and weight {float(form['weight_kg']):g} kg."
        if b < 18.5:
            items.append(_adv("R06", "Tip", "BMI below 18.5 (underweight range)",
                              "Talk to a doctor or nutritionist about a healthy weight.", why, "who_bmi_asia"))
        elif b >= 27.5:
            items.append(_adv("R06", "Important", "BMI at or above 27.5",
                              "For Asian populations, WHO experts suggested 27.5 as a public-health action point for "
                              "higher risk. More activity and a balanced diet help.", why, "who_bmi_asia"))
        elif b >= 23:
            items.append(_adv("R06", "Tip", "BMI 23-27.4 (increased-risk range for Asian populations)",
                              "WHO experts noted that many Asian people have higher risk already below BMI 25. "
                              "Regular activity and a balanced diet help.", why, "who_bmi_asia"))
    # R07 sleep (+ R07b sleep + stress combined)
    sleep = float(form.get("sleep_hours", 8))
    stress = int(float(form.get("stress_level", 1)))
    if sleep < SLEEP_MIN_H and not any(i.rule == "R03" for i in items):
        if stress >= STRESS_HIGH:
            items.append(_adv("R07b", "Important", "Short sleep and high stress together",
                              "Keep fixed bed and wake times, a dark quiet room, no screens or caffeine before bed, "
                              "and short daily relaxation. Talk to someone you trust if stress stays high.",
                              f"Sleep {sleep:g} h (below {SLEEP_MIN_H} h) and stress level {stress}/5.", "who_stress"))
        else:
            items.append(_adv("R07", "Important", "Sleep less than 7 hours",
                              "Adults are recommended to sleep at least 7 hours. Try a regular sleep schedule.",
                              f"You reported {sleep:g} hours of sleep.", "cdc_sleep"))
    # R08 physical activity
    pa = float(form.get("exercise_min_week", 0))
    if pa < PA_MIN_PER_WEEK:
        items.append(_adv("R08", "Important" if pa < 60 else "Tip", "Move more during the week",
                          "WHO recommends at least 150 minutes of moderate activity per week for adults, "
                          "for example brisk walking 30 minutes on 5 days.",
                          f"You reported {pa:g} minutes per week.", "who_pa"))
    # R09 hydration
    water = float(form.get("water_glasses", 8))
    if water < WATER_MIN_GLASSES:
        items.append(_adv("R09", "Tip", "Drink a little more fluid",
                          "A common guide is 6-8 glasses of fluid a day, more in hot weather or when active.",
                          f"You reported {water:g} glasses per day.", "nhs_water"))
    # R10 caffeine
    caffeine = float(form.get("caffeine_drinks", 0))
    if caffeine >= CAFFEINE_HIGH_DRINKS and not any(i.rule == "R03" for i in items):
        items.append(_adv("R10", "Important", "High caffeine intake",
                          "The FDA cites 400 mg a day (about 2-3 large cups of coffee) as an amount not generally "
                          "linked to negative effects for most adults. Your intake may be above that.",
                          f"You reported {caffeine:g} caffeinated drinks per day.", "fda_caffeine"))
    # R11 smoking
    if form.get("smoking") == "current":
        items.append(_adv("R11", "Important", "Smoking",
                          "Tobacco damages nearly every organ. Counselling and support more than double the chance "
                          "of quitting successfully.", "You reported that you currently smoke.", "who_tobacco"))
    elif form.get("smoking") == "former":
        items.append(_adv("R11", "Tip", "Staying smoke-free",
                          "Well done for stopping. Staying tobacco-free protects your heart and lungs.",
                          "You reported that you used to smoke.", "who_tobacco"))
    # R12 stress
    if stress >= STRESS_HIGH and not any(i.rule == "R07b" for i in items):
        items.append(_adv("R12", "Tip", "High stress",
                          "A daily routine, enough sleep, regular exercise and talking with people you trust can "
                          "help. A few minutes of stress-management practice each day is enough to start.",
                          f"You rated your stress {stress}/5.", "who_stress"))
    # R13 known conditions
    if conditions & {"heart_condition", "breathing_condition", "high_blood_pressure", "diabetes", "other"}:
        named = ", ".join(sorted(c.replace("_", " ") for c in conditions if c != "pregnancy"))
        items.append(_adv("R13", "Important", "Follow your own doctor's advice",
                          "PulseGuard is not designed or tested for people with known conditions. Its numbers "
                          "must not change any treatment. Some medicines also change heart rate.",
                          f"You reported: {named}.", "aha_hr"))
    if "pregnancy" in conditions:
        items.append(_adv("R13", "Tip", "Pregnancy",
                          "BMI advice is not shown during pregnancy. You may need more fluids; follow your "
                          "maternity care team's advice.", "You reported pregnancy.", "nhs_water"))
    # R14 non-emergency symptoms
    other = symptoms & OTHER_SYMPTOMS
    if other:
        named = ", ".join(sorted(s.replace("_", " ") for s in other))
        items.append(_adv("R14", "Important", "Talk to a doctor about your symptoms",
                          "See a doctor if palpitations or dizziness keep coming back, last more than a few minutes "
                          "or come with chest pain, breathlessness or fainting (then call 999).",
                          f"You reported: {named}.", "nhs_palpitations"))

    items.sort(key=lambda a: PRIORITY_ORDER[a.priority])
    return {
        "emergency": emergency,
        "sensor_advice_allowed": sensor_ok,
        "items": [asdict(i) for i in items],
        "disclaimer": DISCLAIMER,
    }


DISCLAIMER = ("PulseGuard is an educational student prototype, not a medical device. It does not diagnose "
              "any disease and does not give medicine advice. SpO2 is experimental and uncalibrated. "
              "In an emergency call 999 (Bangladesh).")
