# PulseGuard - start-to-end guide (beginner level)

From an empty laptop to the final demonstration. Do the parts **in order**. Each step says what to do, what you should see, and what to do if it fails.

> **PulseGuard is an educational student prototype, not a medical device.** It does not diagnose disease and gives no medicine advice. SpO2 is experimental and uncalibrated. Blood pressure is not measured.

> **All code in this repository is UNTESTED ON REAL HARDWARE.** The firmware was compile-checked for the ESP32 (core 3.3.13) and the Python code passed automatic tests with **synthetic** data, but nobody has run it on your boards. Expect to fix small things.

---

## ECG SAFETY RULES (repeat these to every group member)
1. While ECG pads are on a person, the ESP32 is powered **only from the power bank**. **No USB cable** to a laptop or charger.
2. **Remove the pads first**, then connect USB to upload code.
3. Only **healthy adult volunteers who signed the consent form**. **Never** anyone with a **pacemaker or implanted device**. Stop if the skin is irritated.
4. Why: the AD8232 has **no isolation**. Mains-powered laptops/chargers can leak a small current; with pads on the skin that current could flow through the body. A power bank has no connection to mains.

---

## Words you will meet
| Word | Simple meaning |
|---|---|
| **ESP32** | Small computer chip with Wi-Fi. It reads the sensors and talks to the laptop |
| **PPG** (photoplethysmography) | Shining light into the fingertip and measuring how much comes back; it changes with each heartbeat |
| **ECG** (electrocardiogram) | Tiny electrical signal of the heart, picked up by skin pads |
| **I2C** | A 2-wire "bus" (SDA = data, SCL = clock) so several chips can share the same wires; each chip has an **address** |
| **ADC** | Analog-to-digital converter: turns a voltage (the ECG) into a number 0-4095 |
| **GPIO** | A numbered pin of the ESP32 |
| **Pull-up resistor** | Resistor that holds a wire at "high" voltage when nobody pulls it low |
| **Sampling rate** | How many measurements per second (Hz) |
| **Window** | A 4-second piece of data sent together |
| **FIFO** | First-in-first-out memory inside a sensor that stores samples until we read them |
| **FreeRTOS task** | A small program that runs "at the same time" as others on the ESP32 |
| **Flask** | Python library to make a small web server |
| **Virtual environment (venv)** | A private folder of Python packages just for this project |
| **Feature** | A number computed from a signal (e.g. "how much the hand moved") that the model uses |
| **Decision Tree** | ML model made of yes/no questions on features; easy to draw and explain |
| **LOSO** | Leave-one-subject-out: test on a person the model has never seen |
| **HRV, RMSSD, SDNN** | Heart-rate variability: how much the time between beats changes |
| **Synthetic data** | Fake data made by a program, only to test that code runs. **Never a result** |

---

## PART 1 - Setup (laptop, about 1-2 hours)

### 1.1 Arduino IDE
1. Download **Arduino IDE 2.x** (Windows, "Win 10 and newer, 64 bits") from https://www.arduino.cc/en/software and install it.
2. Open it. **File > Preferences > Additional boards manager URLs**, paste:
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json` and click OK.
3. **Tools > Board > Boards Manager**, search **esp32**, choose **"esp32 by Espressif Systems"**, select version **3.3.13**, click Install (it downloads a few hundred MB).
   *Why 3.3.13:* it is the newest 3.x release. A 4.0.0 release also exists but is brand new; our code was compile-checked with 3.3.13. If you choose 4.x, things may break.
4. **Tools > Board > esp32 > ESP32 Dev Module**.

### 1.2 USB driver
Look at the small chip near the ESP32's USB socket.
* **CP2102/CP2104:** Silicon Labs "CP210x USB to UART Bridge VCP Drivers".
* **CH340/CH341:** WCH "CH341SER" driver.
Windows 11 often installs it by itself. Check: plug the board in with a **data** cable, open **Device Manager > Ports (COM & LPT)**. You should see e.g. *Silicon Labs CP210x ... (COM5)* or *USB-SERIAL CH340 (COM6)*. In the IDE choose **Tools > Port > COM5** (your number).
*Nothing appears?* Try another cable (many are charge-only), another USB port, then install the driver.

### 1.3 Arduino libraries (Sketch > Include Library > Manage Libraries)
| Search for | Install exactly | Version |
|---|---|---|
| U8g2 | **U8g2** by oliver | 2.37.1 |
| MAX3010x | **SparkFun MAX3010x Pulse and Proximity Sensor Library** | 1.1.2 |
| ArduinoJson | **ArduinoJson** by Benoit Blanchon | 7.4.3 |
Wire, WiFi and HTTPClient come with the ESP32 core. **Do not install any MPU6050 library** (we use Wire.h registers only).
*Why U8g2 for the OLED:* it can send the screen in small strips (`updateDisplayArea`), so animations never block the shared I2C bus for long. *Why SparkFun for the MAX30102:* well maintained, used for start-up and settings; we read its FIFO ourselves so no sample is lost.

### 1.4 Python
1. Download **Python 3.15 (64-bit) Windows installer** (newest 3.15.x) from https://www.python.org/downloads/windows/.
   *Why 3.15:* checked on 16 Dec 2026 that numpy, scipy, pandas, scikit-learn, matplotlib, Flask, fpdf2, Jupyter and all their dependencies have ready-made Windows packages (wheels) for 3.15.
2. In the installer tick **"Add python.exe to PATH"**, then *Install Now*.
3. Open **PowerShell** and check:
   ```powershell
   py --version
   ```
   Expected: `Python 3.15.x`.

### 1.5 Get the project and make the virtual environment
Unzip `PulseGuard.zip` to e.g. `C:\Users\<you>\Documents\PulseGuard`. Then in PowerShell:
```powershell
cd $HOME\Documents\PulseGuard
py -3.15 -m venv .venv
.\.venv\Scripts\Activate.ps1
```
Expected: the prompt now starts with `(.venv)`.
*Error "running scripts is disabled on this system"?* Run once:
```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```
answer `Y`, then activate again.
Install the packages (takes a few minutes):
```powershell
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
python -m pytest -q
```
Expected last line: `20 passed` (these tests use synthetic data only to check the code).

### 1.6 VS Code (optional)
Install VS Code and the "Python" and "Jupyter" extensions to edit files and run the notebook inside VS Code. You can also use the browser Jupyter (Part 5).

---

## PART 2 - Wiring (about 2 hours, EEE members lead)

Read **`docs/wiring_guide.md`** fully. Summary:
1. **Check your boards first** (labels, regulators, pull-ups, MAX30102 SDA/SCL voltage, addresses). Write the results down.
2. Wire **one module at a time** and test it (Part 3) before adding the next.
3. Everything on **3.3 V**, common GND, never 5 V to a sensor whose data pins go to the ESP32.

| Part | ESP32 pin |
|---|---|
| I2C SDA (OLED, MAX30102, MPU6050) | GPIO 21 |
| I2C SCL | GPIO 22 |
| MPU6050 INT | GPIO 23 |
| AD8232 OUTPUT / LO+ / LO- | GPIO 34 / 32 / 33 |
| LEDs (each with its own resistor) | green 25, blue 26, red 27, red 13 |
| Switch 1 / Switch 2 (to GND) | GPIO 18 / 19 |

Before every power-on: do the **pre-power checklist** in the wiring guide (no 3V3-GND short, SDA/SCL not swapped, LED polarity, no pads on anyone while USB is connected).

---

## PART 3 - Testing (one part at a time)

For each test: **File > Open** the `.ino` file, check board/port, click **Upload** (arrow), then **Tools > Serial Monitor** at **115200 baud**. If upload says *"Timed out waiting for packet header"*, hold the **BOOT** button while it says "Connecting...".

| # | Sketch (`firmware/esp32/...`) | Wiring needed | Expected | Worked if |
|---|---|---|---|---|
| 1 | `tests/blink_test` | nothing | `LED ON/OFF` every second, chip info | Text appears (on-board LED may blink) |
| 2 | `tests/i2c_scanner` | one I2C module, then all | `Found device at 0x3C / 0x57 / 0x68`, `3 device(s) found` | All three addresses appear together |
| 3 | `tests/max30102_test` | MAX30102 | `[rate] ~100 samples/s`; IR small without finger, large with finger | Write both IR values down -> set `FINGER_IR_THRESHOLD` in `config.h` halfway |
| 4 | `tests/mpu6050_test` | MPU6050 (+INT) | flat: `az` about 1.00 g, gyro near 0; `INT pin toggles: yes` | Shaking changes the numbers |
| 5 | `tests/ad8232_test` | AD8232 + OLED | **Part A (USB, no person):** `leads OFF`. **Part B (USB unplugged, power bank, pads on):** ECG trace with spikes on the OLED | Spike about once per second at rest |
| 6 | `tests/oled_animation_test` | OLED | Animations cycle; Serial shows full-frame vs. strip transfer time | Smooth animation |
| 7 | `tests/leds_switches_test` | LEDs + switches | LED chase; `Switch 1 PRESSED` / `Switch 2 PRESSED` | Each LED and switch works |
| 8 | `tests/wifi_test` | Wi-Fi only | `Connected! ESP32 IP ...`, then `TCP port open: YES` once the server runs (Part 3.2) | Connects to your 2.4 GHz Wi-Fi |

Copy `secrets.example.h` to **`secrets.h`** in the `wifi_test`, `communication_test` and `pulseguard_main` folders and fill in Wi-Fi name, password and laptop IP (3.2). `secrets.h` is never uploaded to GitHub.

### 3.1 All sensors together
Wire everything and run the I2C scanner again (all 3 addresses). Then go on to the laptop link.

### 3.2 Laptop link
1. **Find your laptop's IPv4 address:** PowerShell `ipconfig` -> section *Wireless LAN adapter Wi-Fi* -> **IPv4 Address**, e.g. `192.168.0.105`. Put it in `secrets.h` (`SERVER_HOST`). It can change after a restart: check it every time.
2. **Make the network "Private"** (Settings > Network & internet > Wi-Fi > your network > Network profile type: **Private**).
3. **Firewall rule for port 5000** (PowerShell **as Administrator**, once):
   ```powershell
   New-NetFirewallRule -DisplayName "PulseGuard Flask 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -Profile Private
   ```
4. **Start the server** (normal PowerShell):
   ```powershell
   cd $HOME\Documents\PulseGuard
   .\.venv\Scripts\Activate.ps1
   cd backend
   python app.py
   ```
   Expected: a banner with `Model 1: NOT TRAINED -> rule baseline answers` and `Dashboard / ESP32 address: http://192.168.0.105:5000`. Flask listens on `0.0.0.0`, which means "every network card", so other devices can reach it.
5. Open `http://localhost:5000` on the laptop. On your **phone** (same Wi-Fi) open `http://192.168.0.105:5000`.
6. Upload `firmware/esp32/communication_test`. Expected in Serial Monitor every 2 s:
   `POST /predict seq=1 -> HTTP 200 in 35 ms`, `reply: {..."status":"TEST"...}`, `seq check: OK`. This is a clearly labelled TEST reply, no ML.
7. Upload **`pulseguard_main`**. Serial Monitor: sensor checks, `Wi-Fi OK`, `[PC] server answered /health`, then one line per window: `[NET] seq 1 sent (23xxx bytes) rtt 60 ms`. OLED: boot animation, check list, then live screens. Dashboard *Live* tab shows waveforms. Without trained models the OLED shows a small **RULE** tag and the dashboard says "Rule baseline - model not trained yet".
8. Go to **Data collection**, record 30 s with participant `T00` as a test, stop, and check `ml\dataset\raw\T00\...` contains `windows.jsonl` and CSV files. (Delete the `T00` folder afterwards.)

*No hardware yet?* With the server running, `python tools\fake_esp32.py` sends **SYNTHETIC** windows. The dashboard shows a purple "SYNTHETIC TEST DATA - NOT A RESULT" banner.

---

## PART 4 - Collecting data (see `docs/dataset_protocol.md`)

* **How many people:** **8 adults** (minimum 6). Leave-one-subject-out needs several people; 8 x ~35 min is realistic in one week.
* **Each person:** signs the consent form (in the protocol file) -> gets an ID P01...P08 (no names in any file) -> ESP32 on **power bank only** -> pads on -> sits with forearm on the table.
* **Model 1** (about 20 min): 4 conditions x 2 repetitions x 60 s: still finger (`ACCEPT_READING`), controlled hand movement (`KEEP_STILL`), bad placement/loose/torch light (`REPOSITION_SENSOR`), finger on-off (`REPEAT_MEASUREMENT`). Random order, written down.
* **Model 2** (about 12 min): 2 min sitting calmly after 5 min rest (`RESTED`) -> 2 min stair steps -> 2 min sitting immediately after (`NOT_RESTED`).
* **Buttons:** recordings are started and stopped on the dashboard *Data collection* page by the operator (participant ID, protocol, condition = **label**, repetition). The ESP32 switches are not needed during recording.
* **Labels** are saved in each recording's `meta.json` and folder name.
* **Bad recordings:** decided by the rules in the protocol (did not follow instruction, < 10 windows, pads off during a still recording) and written in `ml/dataset/discard_log.md` **before** training. Never discard because the model got it wrong.

---

## PART 5 - Training (CSE members lead)

```powershell
cd $HOME\Documents\PulseGuard
.\.venv\Scripts\Activate.ps1
jupyter notebook ml\notebooks\PulseGuard_ML.ipynb
```
Your browser opens the notebook. Run the cells **one by one** with **Shift+Enter**, top to bottom, and read the text cells.
* **Section 2** shows a table of windows per participant and condition: check nothing is missing.
* **Section 4** gives the person-wise (LOSO) comparison of (a) rule baseline, (b) PPG-only tree, (c) PPG+MPU6050 tree.
  * **Accuracy** = share correct. **Precision** = when it says X, how often X is right. **Recall** = of all real X, how many it found. **Macro-F1** = average F1 over the 4 classes, so small classes count as much as big ones.
  * **Confusion matrix:** rows = what really happened, columns = what the system said; the diagonal is correct, off-diagonal cells show which classes get mixed up.
  * **Person-wise test:** every number comes from a person the model never saw, so it shows how it works for a new user. Mixing windows of the same person into train and test would give falsely high scores (data leakage).
* **If results are poor:** look at the confusion matrix (which classes mix?), check the recordings of the worst participant, make conditions clearer, add participants, try the balanced class weight (already in the search). Report the real numbers honestly, even if the tree does not beat the rules.
* **How models get into the server:** the notebook saves `ml\models\model1_signal_quality.joblib` and `model2_resting_state.joblib`. Stop the server (Ctrl+C) and start it again: the banner now says `Model 1: loaded`. The server checks the saved feature order and refuses to start if `features.py` changed after training.

---

## PART 6 - Running the full system (every time, in this order)
1. **Router / phone hotspot on** (2.4 GHz). Laptop connected to it.
2. **Laptop:** `ipconfig` -> IPv4 still the same as in `secrets.h`? If not, edit `secrets.h` and re-upload `pulseguard_main` (pads OFF, USB on, upload, USB off).
3. **Server:** activate venv, `cd backend`, `python app.py`. Note the address in the banner.
4. **Firewall check:** open `http://<IPv4>:5000/health` on your **phone**. Expected: `{"ok": true, ...}`.
5. **ESP32 on the power bank** (USB from laptop unplugged). Watch the OLED: all ticks, "Connecting to PC", then the live screen.
6. **Dashboard** on laptop and/or phone: *Live* tab shows "Live - window #..." and moving waveforms.
7. Only now put the **pads** on the volunteer.

---

## PART 7 - Demonstration day

### 7.1 Checklist (day before + morning)
- [ ] Power bank fully charged (+ a second one if possible)
- [ ] Fresh electrode pads (at least 6), tissues/water to clean skin
- [ ] Laptop charged; server starts; models loaded (banner)
- [ ] Laptop IPv4 checked at the venue; `secrets.h` matches (or use your **phone hotspot** with a fixed known IP: test this at home!)
- [ ] Backup: phone hotspot set up and tested with the ESP32
- [ ] A **real recorded session** for REPLAY mode, tested
- [ ] A **pre-saved PDF report** from a real earlier health check
- [ ] Printed: consent form, wiring diagram, results tables, this Q&A
- [ ] Breadboard wires pressed in, photo of the correct wiring on your phone
- [ ] Volunteer is a group member (adult, healthy, consented, no implant)

### 7.2 Minute-by-minute script (about 12 minutes)
| Time | Who | Action | What to say |
|---|---|---|---|
| 0:00-1:00 | Member 1 | Title slide / show device | "PulseGuard is a low-cost prototype that tells you **whether a heart-rate reading can be trusted** and what to do about it, and then gives sourced lifestyle advice. It is an educational prototype, not a medical device." |
| 1:00-2:00 | Member 2 | Point at the parts | "One ESP32 reads PPG at 100 Hz, ECG at 250 Hz and motion at 50 Hz, sends 4-second windows over Wi-Fi to the laptop, and shows the answer on the OLED and LEDs. The ML runs on the laptop. We changed this from the proposal and told the teacher in our amendment." |
| 2:00-2:30 | Member 3 | Volunteer places finger + pads (power bank only) | "For safety the device runs only on a power bank while pads are on." |
| 2:30-3:00 | | Still finger -> **ACCEPT** (green LED, check mark) | "Still and well placed: Model 1 accepts the reading." |
| 3:00-3:30 | | Move the hand -> **KEEP STILL** (blue LED, shaking hand) | "The MPU6050 sees the movement; 67.5% of our survey respondents named movement as a cause of bad readings." |
| 3:30-4:00 | | Finger on its side / torch -> **REPOSITION** (red LED, arrow) | "Poor contact or light leak." |
| 4:00-4:30 | | Lift finger on and off -> **REPEAT** (red LED, spinning arrow) | "Incomplete or interrupted window." |
| 4:30-5:00 | | Remove one ECG pad -> **LEADS OFF** | "This is a clear rule, not ML: the AD8232's lead-off pins." |
| 5:00-6:00 | Member 4 | Dashboard: health form | "Anonymous ID, adults only. Every field is used by at least one rule." |
| 6:00-7:30 | | Press Switch 1, countdown (60 s) | "Only seconds that Model 1 accepts count. If I move, the countdown pauses." (move briefly to show it) |
| 7:30-9:00 | | Results: OLED pages + dashboard advice | "Heart rate, HRV, Model 2's rested state, experimental SpO2. Each advice item has a priority, the exact data that triggered it, and a WHO/CDC/AHA/NHS source." |
| 9:00-9:30 | | Download the PDF | "A report the user can keep." |
| 9:30-11:00 | Member 5 | Results slide | Real numbers from `ml/results` (LOSO table, confusion matrix, Bland-Altman, latency) |
| 11:00-12:00 | All | Limitations + questions | Small sample, needs laptop + Wi-Fi, SpO2 uncalibrated, AD8232 not clinical |

### 7.3 Backup plan
| Failure | Do this |
|---|---|
| Venue Wi-Fi blocks devices / no Wi-Fi | Switch laptop and ESP32 to the **phone hotspot** (pre-configured in `secrets.h` of a second tested build, or edit + re-upload with pads OFF) |
| A sensor stops working | Re-seat wires (photo of correct wiring), run the I2C scanner; if it can't be fixed, continue with **REPLAY** of a real session |
| Laptop / server crashes | Restart `python app.py` (ESP32 buffers ~16 s and recovers by itself) |
| Everything fails | Show the **REPLAY** of your own real recording (big REPLAY label - say so) and the **pre-saved PDF** |
Never present synthetic data as a demonstration of real readings.

### 7.4 Likely teacher questions (with simple answers)
1. **What changed from the proposal and why?** One ESP32 instead of Mega + ESP32, ML on the laptop, laptop dashboard, AD8232 reference, health advice added. Fewer boards and no level shifter; the ML and health pipeline is easier to build, update and keep identical between training and live use on a PC. We wrote an amendment note.
2. **Why is the ML on the PC and not the ESP32?** We added ECG/HRV processing, two models and a rule engine. On the PC the exact same Python feature code is used for training and live inference, so there is no mismatch. The trade-off is that live use needs the laptop and Wi-Fi. On-device inference is future work.
3. **Then is it still "embedded"?** The embedded part is real-time sampling with FreeRTOS tasks, I2C bus sharing, buffering, display and communication on the ESP32. We suggested a revised title.
4. **Why a Decision Tree?** Small data set, few features, fast, and explainable: we can draw the tree and show exactly which question led to "keep still". Deep networks need far more data.
5. **How do you avoid data leakage?** Leave-one-subject-out: the test person's windows are never in training, windows don't overlap, and hyper-parameters are tuned only on the training people.
6. **Where do the labels come from?** From the controlled condition we recorded (experimental ground truth), not from our rules. Using rule outputs as labels would be circular.
7. **What are your 6 features?** Pulse size/light level, IR level, beat interval regularity, signal-to-noise, acceleration variability, gyroscope energy. Each targets one cause from the survey.
8. **Why compare with a rule baseline and a PPG-only model?** To show whether learning helps over fixed thresholds, and whether the MPU6050 adds value over PPG alone. We report whatever the numbers show.
9. **Why no blood pressure?** The MAX30102 only measures reflected light; BP needs a cuff or a validated, per-person calibrated method. Showing a number would mislead.
10. **Is the SpO2 accurate?** No. It is an uncalibrated ratio-of-ratios estimate (110 - 25R). Real oximeters are calibrated on people. We label it experimental and never use it for a claim; even the FDA warns that real pulse oximeters have limitations (skin pigmentation, poor circulation, nail polish).
11. **Why ADC1 (GPIO34) for the ECG?** ADC2 is used by the Wi-Fi driver, so readings on ADC2 fail while Wi-Fi is on. GPIO34 is ADC1 and input-only, which is fine because we only read it.
12. **Why these sampling rates?** ECG 250 Hz gives 4 ms timing for sharp R-peaks (HRV); PPG 100 Hz is plenty for a pulse below 4 Hz; motion 50 Hz covers hand movement.
13. **How do you keep sampling steady while the OLED animates?** FreeRTOS: the ECG task (highest priority) uses only the ADC; the MAX30102 stores samples in its own FIFO; the OLED is sent in 8 small strips (~3 ms each) with a mutex, so the bus is never blocked long.
14. **What if Wi-Fi drops?** The ESP32 keeps sampling, buffers ~16 s, shows PC OFFLINE, sends the backlog later, and never shows an old result as current (sequence number + 10 s staleness check).
15. **How is the ECG made safe?** Power bank only while pads are on, pads off before USB, healthy consenting adults, no implants. The AD8232 is not isolated.
16. **How good is your heart rate?** We compared MAX30102 HR with simultaneous AD8232 ECG HR: MAE/RMSE/bias = (your numbers). It is a reference comparison, not medical validation, because the AD8232 is a hobby single-lead module.
17. **How does the health advice work? Is it ML?** Transparent rules in `health_rules.py`, each with a priority, the exact triggering data, and a WHO/CDC/AHA/NHS/FDA source. Model 2 (rested or not) is the ML input. We did not train a model to copy rules.
18. **What if the reading is bad?** Then no advice uses sensor values; the user is asked to measure again.
19. **What about emergencies?** Chest pain, fainting or severe breathing difficulty on the form -> "Seek medical help immediately, call 999", no measurement. That's a rule, not ML.
20. **Why WHO Asian BMI action points?** WHO experts found many Asian people have higher risk below BMI 25 and suggested action points 23 and 27.5; they did not set official separate cut-offs, so we word it carefully.
21. **How many participants and why?** (your N, recommended 8): enough for leave-one-subject-out to be meaningful within our time. It's still small, which is a limitation.
22. **How did you handle class imbalance?** Planned equal recording time per class, macro-F1, and `class_weight="balanced"` tried in the search.
23. **Are the 40 survey respondents your participants?** No. They only answered the survey. Hardware participants are separate consenting adults.
24. **The survey said 55% want offline use. Does it work offline?** No internet is needed (local Wi-Fi only), but live recommendations need the laptop. That is an honest limitation we discuss.
25. **What does the ESP32 decide by itself?** Only basic checks: sensor present, finger present (IR level), leads off. No ML.
26. **What is RMSSD?** Root mean square of differences between neighbouring beat intervals; usually higher when relaxed, lower after exercise or stress.
27. **Did you use synthetic data?** Only to test that the code runs, always labelled "SYNTHETIC: NOT A RESULT" and saved separately. All reported results come from real recordings.
28. **What did it cost?** (your receipt table total).

---

## PART 8 - Time plan (14 working days, adjust to your deadline)

Roles: **CSE** (Fairuz Faiyaz, Md Mahmud Hasan): software, ML, dashboard. **EEE** (Sahriar Nazim Nehal, Md. Shakib Ul Hasan Showad, Mirza Mohammad Rakib): wiring, sensors, ECG safety.

| Day | Fairuz (CSE) | Mahmud (CSE) | Nehal (EEE) | Showad (EEE) | Rakib (EEE) |
|---|---|---|---|---|---|
| 1 | Send amendment note to teacher; install Python + venv, run pytest | Install Arduino IDE, core, libraries; blink test | Board checks (labels, regulators, pull-ups), multimeter on resistors | MAX30102 pull-up voltage check; I2C scanner | Read safety rules; prepare consent forms; plan pad placement |
| 2 | Server + dashboard with `fake_esp32.py` | Firmware tests 3-4 with EEE | Wire MAX30102 + MPU6050, tests 3-4 | Wire OLED, LEDs, switches, tests 6-7 | Wire AD8232, test 5 (Part A, then Part B on power bank) |
| 3 | Firewall, IP, phone dashboard | `wifi_test`, `communication_test` | All sensors together, scanner | Breadboard tidy-up, photo of wiring | ECG signal quality (pad placement trials) |
| 4 | `pulseguard_main` end-to-end with team | Fix firmware issues from Serial Monitor | Tune `FINGER_IR_THRESHOLD`, LED current | Test offline/stale behaviour | Test leads-off behaviour |
| 5 | Practice data-collection run (T00), check files | Read notebook, run with `USE_SYNTHETIC=True` | Recruit 8 volunteers, schedule | Prepare demo props (torch, stair step) | Consent forms signed |
| 6-8 | Operate dashboard during recordings | Check each recording, discard log | Pads + safety supervision | Give condition instructions | Exercise step supervision (Model 2) |
| 9 | Run notebook on real data | Analyse confusion matrices, write results | Measure ESP32 heap/flash, RTT, packet loss (10-min run) | Power measurement (if meter), cost table | Bland-Altman discussion (ECG reference limits) |
| 10 | Load models, full system test (checklist A) | Fix bugs | Re-test hardware after any changes | Record REPLAY session + pre-saved PDF | Screenshots, photos for `media/` |
| 11-12 | Report: methods, ML, results | Report: software, dashboard, health rules | Report: hardware, wiring, safety | Report: evaluation, cost, SDGs | Report: literature, limitations; slides |
| 13 | Rehearse demo (script 7.2) | Rehearse; Q&A practice | Rehearse hardware setup in < 5 min | Backup plan test (hotspot) | Q&A practice |
| 14 | Final submission, GitHub push | Final checks | Pack hardware | Pack spares | Print documents |

---

## Appendix - GitHub (PowerShell)
Create an **empty private** repository on github.com named `PulseGuard` (no README). Then:
```powershell
cd $HOME\Documents\PulseGuard
git init
git add .
git status          # check: NO secrets.h, NO .venv, NO ml/dataset/raw files, NO backend/data
git commit -m "PulseGuard: initial repository (untested on hardware)"
git branch -M main
git remote add origin https://github.com/<your-username>/PulseGuard.git
git push -u origin main
```
**Never commit:** `secrets.h`, Wi-Fi passwords, participant names, real raw recordings (`ml/dataset/raw`), `backend/data`, `.venv`. They are already in `.gitignore`.
**Safe to publish:** code, docs, trained `.joblib` models (they contain tree rules, not raw signals), aggregated result tables and plots in `ml/results`, screenshots without personal data.
