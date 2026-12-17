# Troubleshooting

## Arduino IDE / upload
| Problem | Likely cause | Fix |
|---|---|---|
| No COM port appears | Charge-only USB cable, or missing driver | Use a data cable (try another). Install CP210x or CH340 driver (guide part 1). Device Manager > Ports (COM & LPT) |
| `Failed to connect to ESP32: Timed out waiting for packet header` | Board not in download mode | Hold the **BOOT** button, click Upload, release BOOT when "Connecting..." appears |
| `A fatal error occurred: ... port is busy` | Serial Monitor or another program has the port | Close Serial Monitor / other IDE windows, unplug and replug |
| `secrets.h: No such file or directory` | You did not create it | Copy `secrets.example.h` to `secrets.h` in the same sketch folder |
| `MAX30105.h: No such file` / `U8g2lib.h` / `ArduinoJson.h` | Library not installed | Library Manager: install the exact names in the guide |
| Warning `"I2C_BUFFER_LENGTH" redefined` | Comes from the SparkFun library on ESP32 | Harmless; ignore |
| Errors about `timerBegin` or other timer functions | Old ESP32 core | PulseGuard does not use hardware timers; make sure you installed core **3.3.13** |
| Sketch too big | Wrong partition | Tools > Partition Scheme > "Default 4MB with spiffs" (the main sketch used 85% in our compile check) |
| Garbage characters in Serial Monitor | Wrong baud rate | Set 115200 |

## Sensors
| Problem | Fix |
|---|---|
| I2C scanner finds nothing | 3V3/GND wiring, SDA/SCL swapped, loose breadboard row, MAX30102 1.8 V pull-ups (wiring guide section 1) |
| Scanner finds a device at 0x3D instead of 0x3C | Change `ADDR_OLED` in `config.h` and in the test sketches |
| MPU6050 at 0x69 | AD0 is high: change `ADDR_MPU6050`, or connect AD0 to GND |
| MPU6050 WHO_AM_I is 0x70/0x72/0x98 | Clone chip; usually still works with the same registers |
| MAX30102 found but IR is always small | Finger not covering both LEDs, board upside down, or LED current too low (raise `0x1F` in `setup(...)` carefully, e.g. 0x3F) |
| IR jumps to 262143 (maximum) | Saturated: too much light. Lower the LED current (e.g. 0x0F) or ADC range 16384 |
| ECG flat at 0 or 4095 | Wrong pin (must be GPIO34), AD8232 not powered, OUTPUT not connected |
| ECG very noisy | Cables moving, old pads, person talking/moving, USB laptop on charger (also a safety issue!). Use the power bank |
| "LEADS OFF" / "NO ECG" though pads are on | Fresh gel pads, clean skin (wipe, let dry), all 3 pads snapped on (RA red, LA yellow, RL green). Check LO+ goes to GPIO 32, LO- to 33, OUTPUT to 34. Serial Monitor prints `[ECG] LO+=.. LO-=..` every 5 s: 1 = that pad is off. If the ECG wave looks fine but LO stays 1, set `ECG_USE_LO_PINS 0` in `config.h` |
| LEDs do not light | Reversed LED (long leg to the GPIO side), resistor too big, wrong GPIO |
| A switch "presses itself" | Switch wired to 3V3 instead of GND, or legs rotated 90° on the breadboard |

## Wi-Fi and laptop link
| Problem | Fix |
|---|---|
| ESP32 never connects | 2.4 GHz network only; check SSID/password spelling (case-sensitive); move closer |
| "TCP port open: NO" / PC OFFLINE | Server not running; wrong IP in `secrets.h` (run `ipconfig` again, IPs can change); firewall rule missing; laptop network set to *Public* |
| Works on laptop browser, not from phone/ESP32 | Windows Firewall: add the inbound rule for port 5000 (guide); server must listen on `0.0.0.0` |
| University/guest Wi-Fi blocks devices from seeing each other ("client isolation") | Use a phone hotspot or your own router |
| `HTTP -1` or `-11` in Serial Monitor | Connection refused/timeout: same as PC OFFLINE |
| Dashboard says "Stale" | No window arrived for 10 s: check the ESP32 is powered and online |

## Python / server
| Problem | Fix |
|---|---|
| `py` is not recognised | Install Python from python.org with "Add python.exe to PATH" ticked, reopen PowerShell |
| `Activate.ps1 cannot be loaded because running scripts is disabled` | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`, answer `Y`, try again |
| `ModuleNotFoundError` | Virtual environment not active (prompt must start with `(.venv)`), then `pip install -r backend\requirements.txt` |
| `REFUSING TO START: ... feature order ...` | `features.py` changed after training: re-run the notebook |
| Server says `Model file not found` | Normal before training: the rule baseline answers (OLED tag RULE) |
| `Address already in use` | Another server is running: close it, or change `PORT` in `config.py` and `SERVER_PORT` in `secrets.h` |
| PDF download fails | Look at the PowerShell window for the error; make sure `fpdf2` is installed |

## Notebook
| Problem | Fix |
|---|---|
| "No recordings found" | Record data first, or set `USE_SYNTHETIC = True` only to test the code |
| "needs at least 2 participants" | Person-wise testing needs several people |
| Results very poor | Check discarded/bad recordings, clearer conditions, more people, look at which classes are confused; report honestly |
