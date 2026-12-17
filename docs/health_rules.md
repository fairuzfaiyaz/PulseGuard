# Health recommendation rules

Code: `backend/health_rules.py`. These are **transparent rules**, not a trained model. Model 2 only supplies `RESTED` / `NOT_RESTED`.
No diagnosis, no disease names as conclusions, no medicine advice. Every source below was opened and checked on 16 Dec 2026.

## Priorities
* **Urgent:** act soon, or several warning signs together (re-measure and talk to a doctor).
* **Important:** a clear lifestyle gap or something to discuss with a doctor.
* **Tip:** small improvement or positive feedback.
* The **emergency banner** is separate and always on top.

## Gates
* **Adults only (R00):** the form rejects age < 18.
* **Emergency (R01):** symptoms *chest pain*, *fainting* or *severe difficulty breathing* -> "**Seek medical help immediately**" (call 999, Bangladesh national emergency number), no measurement is started. Decided by a rule, never ML. Sources: [NHS chest pain](https://www.nhs.uk/symptoms/chest-pain), [NHS shortness of breath](https://www.nhs.uk/conditions/shortness-of-breath/), [NHS fainting](https://www.nhs.uk/conditions/fainting/).
* **Quality gate (R02):** if fewer than 60% of the health-check windows were accepted by Model 1, or no heart rate could be measured, **no advice uses sensor values**; the user is asked to measure again.

## Rules

| Rule | Data that triggers it | Priority | Advice (short) | Source |
|---|---|---|---|---|
| R03 combined | resting HR > 100 **and** (sleep < 7 h **or** >= 4 caffeinated drinks/day) | Urgent | Rest 10 min without caffeine, re-measure; if repeatedly > 100 at rest, talk to a doctor; sleep/caffeine changes | [AHA: All About Heart Rate](https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse) (resting range 60-100; emotions, exercise, temperature raise it) |
| R04 | resting HR > 100 (no R03) | Important | Re-measure; talk to a doctor if often > 100 | AHA (as above) |
| R04 | resting HR < 60 | Tip | Common when fit; see a doctor if dizzy/faint | AHA (athletes often lower) |
| R04 | 60-100 | Tip | Positive feedback | AHA |
| R05 | Model 2 = NOT_RESTED (uses ECG HR, SDNN, RMSSD) | Tip | Sit quietly 5-10 min, re-measure | AHA (exercise and emotions raise HR) |
| R15 | uncalibrated SpO2 estimate < 94% | Tip | Number is NOT calibrated; if short of breath/unwell, check with a proper pulse oximeter or doctor | [FDA: limitations and accuracy of pulse oximeters](https://www.fda.gov/news-events/fda-brief/fda-brief-fda-warns-about-limitations-and-accuracy-pulse-oximeters) |
| R16 trend | previous session of the same anonymous ID | Tip | HR lower / higher / unchanged (5 bpm band) | AHA |
| R06 BMI | height + weight (skipped if pregnant) | <18.5 Tip; 23-27.4 Tip; >= 27.5 Important | Balanced diet + activity | [WHO Expert Consultation, Lancet 2004;363:157-163](https://doi.org/10.1016/S0140-6736(03)15268-3) |
| R07 | sleep < 7 h | Important | Regular sleep schedule | [CDC: adults need at least 7 hours](https://www.cdc.gov/sleep/data-research/facts-stats/adults-sleep-facts-and-stats.html) |
| R07b combined | sleep < 7 h **and** stress >= 4/5 | Important | Sleep routine + stress tips together | [WHO: Stress Q&A](https://www.who.int/news-room/questions-and-answers/item/stress) |
| R08 | exercise < 150 min/week (< 60 = Important) | Tip/Important | Aim for 150 min moderate activity | [WHO physical activity fact sheet](https://www.who.int/news-room/fact-sheets/detail/physical-activity) |
| R09 | water < 6 glasses/day | Tip | 6-8 glasses of fluid a day | [NHS: water, drinks and hydration](https://www.nhs.uk/live-well/eat-well/food-guidelines-and-food-labels/water-drinks-nutrition/) |
| R10 | >= 4 caffeinated drinks/day | Important | FDA cites 400 mg/day (~2-3 large coffees) for most adults | [FDA: How much caffeine is too much?](https://www.fda.gov/consumers/consumer-updates/spilling-beans-how-much-caffeine-too-much) |
| R11 | smoking current / former | Important / Tip | Support more than doubles quit success / stay smoke-free | [WHO tobacco fact sheet](https://www.who.int/news-room/fact-sheets/detail/tobacco) |
| R12 | stress >= 4/5 (no R07b) | Tip | Routine, sleep, exercise, social contact | WHO Stress Q&A |
| R13 | known conditions | Important | Follow your own doctor; PulseGuard not designed for known conditions; medicines can change HR | AHA |
| R13 | pregnancy | Tip | No BMI advice; follow maternity team | NHS water page (more fluids may be needed) |
| R14 | palpitations or dizziness (non-emergency) | Important | See a doctor if they recur/last; call 999 with chest pain, breathlessness or fainting | [NHS: heart palpitations](https://www.nhs.uk/conditions/heart-palpitations/) |

## Every form field is used
| Field | Rules |
|---|---|
| age | R00 |
| height, weight | R06 |
| sleep hours | R07, R07b, R03 |
| water | R09 |
| caffeine | R10, R03 |
| smoking | R11 |
| exercise | R08 |
| stress | R12, R07b |
| known conditions | R13, R06 (pregnancy) |
| symptoms | R01, R14 |

`sex` was **removed** from the form: no rule with a verified source needed it. (`tests/test_health_rules.py` fails if a field is not used.)

## About the WHO Asian BMI cut-offs (for a Bangladeshi user)
The WHO expert consultation (2004) found that many Asian populations have high risk of type 2 diabetes and cardiovascular disease at BMIs **below 25**. Observed risk cut-offs ranged from 22 to 25 kg/m² (high risk 26-31) and differed between Asian populations, so the consultation **did not set separate official cut-offs**. It kept the international categories (18.5 / 25 / 30) and suggested extra **public-health action points at 23, 27.5, 32.5 and 37.5**. PulseGuard uses 23 and 27.5 because they are the most relevant to South Asian users, and says "increased-risk range for Asian populations" rather than "overweight/obese". Limitation: the consultation's data for South Asia were limited, and BMI does not measure body fat directly.

## Not included on purpose
Blood pressure (not measurable reliably with these sensors), diagnosis of arrhythmia, any medicine advice, any claim from SpO2.
