# Dataset protocol

> Nothing here has been recorded yet. Fill in the tables with what you actually do.

## 1. Who

* **Adults (18+)** who agree and sign the consent form, feel well today, and have **no** heart or breathing condition, **no pacemaker or implanted device**, and no skin problem where pads go.
* **Recommended number: 8 participants** (at least 6). Why: person-wise testing (leave-one-subject-out) trains on N-1 people and tests on the remaining one. With fewer than ~6 people each fold has very little training variety and results jump around a lot; 8 people is still realistic for a 5-member group in about one week (about 35 minutes each). More is better if time allows.
* The 40 survey respondents are **not** participants unless they separately volunteer and sign the consent form.
* Use anonymous IDs **P01, P02, ...** Keep the list linking IDs to names on paper, separately, and destroy it after the project. Never type names into the dashboard or files.

## 2. Equipment check before each participant
Fresh pads, power bank charged, ESP32 on the **power bank** (no USB), laptop server running, dashboard *Device* card shows all sensors OK, room light normal (no direct sunlight on the sensor).

## 3. Model 1 protocol (signal quality), about 20 minutes per person

The participant sits, back supported, forearm resting on the table. ECG pads on (arm placement). The **operator** selects participant, protocol `M1`, condition and repetition on the *Data collection* page, presses **Start recording**, gives the instruction, and presses **Stop** after 60 s. The recorded condition is the label.

| Condition (label) | What the participant does | Duration | Repetitions |
|---|---|---|---|
| `ACCEPT_READING` | Fingertip resting still and correctly on the sensor, normal light pressure | 60 s | 2 |
| `KEEP_STILL` | Finger stays on the sensor, but the hand makes controlled movements: tapping the table, small wrist rotations, waving gently (operator demonstrates) | 60 s | 2 |
| `REPOSITION_SENSOR` | Badly placed sensor: (a) only the side of the finger touching, (b) very light/loose contact, (c) phone torch shining at the sensor from the side (light leak). 20 s each | 60 s | 2 |
| `REPEAT_MEASUREMENT` | Finger lifted on and off the sensor every 2-3 s (operator counts aloud) | 60 s | 2 |

60 s = 15 windows; 4 conditions x 2 repetitions = **120 windows per person**, ~960 windows for 8 people. Randomise the order of conditions per person (write the order down). Rest 30 s between recordings.

## 4. Model 2 protocol (resting state), about 12 minutes per person

| Step | Condition (label) | What happens | Duration |
|---|---|---|---|
| 1 | `RESTED` | Sit quietly for 5 minutes first (not recorded), then record sitting calmly, finger still on the sensor | 2 min |
| 2 | (no recording) | Light exercise: 2 minutes of stair steps or stepping on the spot. Stop at once if the person feels unwell | 2 min |
| 3 | `NOT_RESTED` | Sit down immediately, pads and finger on, start recording within 30 s | 2 min |
| 4 | | Rest 5 min, then optionally repeat steps 1-3 once | |

Each 2-min recording gives two 60-s segments. 2 conditions x 1-2 repetitions x 2 segments = 4-8 segments per person.
No one who feels unwell, is pregnant, or has a heart/breathing problem does the exercise step.

## 5. How labels are saved
The dashboard writes each recording to `ml/dataset/raw/<participant>/<recording_id>/`:
`meta.json` (participant, protocol, condition, repetition, times, notes), `windows.jsonl` (every raw window), plus `ecg.csv`, `ppg.csv`, `imu.csv`, `windows.csv`. The folder name repeats the label so mistakes are easy to see.

## 6. Spotting and discarding bad recordings (decide BEFORE training)
Write each decision in a log (`ml/dataset/discard_log.md`): recording ID, reason, who decided.
* The operator saw that the participant did **not** follow the instruction (e.g. moved during `ACCEPT_READING`) -> discard.
* Fewer than 10 windows in a recording (stopped too early) -> discard.
* `ACCEPT_READING` or `RESTED` recording where the dashboard showed "ECG pads off" most of the time -> discard (pads problem).
* Never discard a recording because "the model got it wrong". That would be cheating.

## 7. Consent form (print one per participant)

> **PulseGuard student project - consent to take part**
> Microprocessor and Embedded Systems (4103), AIUB, Group 03.
>
> * I am 18 years or older. I do not have a pacemaker or other implanted electronic device, and I have no known heart or breathing condition.
> * I understand that PulseGuard is an **educational student prototype, not a medical device**. It will not diagnose anything, and any number it shows may be wrong.
> * I agree to wear 3 sticky ECG pads and to rest a fingertip on a light sensor while sitting, and (Model 2 only) to do 2 minutes of light stepping.
> * The device runs on a battery power bank. I may feel nothing; if my skin itches or hurts, I will say so and the pads will be removed.
> * My data will be stored only with an anonymous code (e.g. P03). My name will not be stored with the data and will not appear in any report.
> * Anonymous recordings (coded, no name) will be used in the course report and presentation **and published in the project's public GitHub repository**, together with my answers to the health form (age, height, weight, lifestyle).
> * I can **stop at any time** without giving a reason, and ask for my recordings to be deleted until the report is submitted.
>
> Participant code: ______  Signature: ____________  Date: ________
> Group member present: ____________

## 8. Data protection
The group decided to publish the anonymous recordings in the public GitHub repository (`ml/dataset/raw/`, `backend/data/`).
* Use only codes (`P01`...), never names, in every ID and notes field.
* Every participant must sign the consent form **above** (it says the data is published). Participants who signed the older form
  (which said "raw recordings will not be published online") should be asked again; if someone says no, delete their folder and push.
* Secrets (`secrets.h`, Wi-Fi password) are still never committed.
