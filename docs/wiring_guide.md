# Wiring guide

> **Untested on real hardware.** Breakout boards from different sellers are NOT identical. Do the "check your boards" steps first and trust **your** board's printed labels over this document.

## 0. ECG electrical safety (read before anything else)

* While ECG pads are on a person, the ESP32 must be powered **only from the power bank**. **No USB cable** to a laptop, and no wall charger, at the same time.
* **Remove the pads before** you plug in USB to upload code or open the Serial Monitor.
* Only **healthy adult volunteers who agree** (signed consent). **Never** use it on anyone with a **pacemaker or any implanted electronic device**. Stop at once if the skin gets red, itchy or sore.
* **Why:** the AD8232 module has **no isolation**. A laptop on its charger, or a wall charger, is connected to mains electricity. If that equipment has a fault or a small leakage current, the current could find a path through the wires and pads into the person's body. A power bank is a small isolated battery with no connection to mains, so there is no such path.

## 1. Check YOUR boards before wiring (write the answers down)

| Check | How | What you want |
|---|---|---|
| ESP32 board name and USB chip | Read the small chip next to the USB socket: **CP2102** (or CP2104) or **CH340** (CH340C/G/K) | Install the matching driver (guide part 1) |
| Pin labels on every board | Read the printed text. MAX30102 boards may say VIN, SDA, SCL, INT, IRD, RD, GND. AD8232 says GND, 3.3v, OUTPUT, LO-, LO+, SDN. GY-521 says VCC, GND, SCL, SDA, XDA, XCL, AD0, INT | Wire by label, never by position |
| Regulator on each breakout | Look for a small 3- or 5-legged black part (e.g. marked "662K" on GY-521, or a 1.8 V regulator on MAX30102 boards) | Know what each board does with its supply |
| Pull-up resistors | Small resistors marked 472 (4.7 kΩ) or 103 (10 kΩ) near SDA/SCL | Note how many boards have them |
| **MAX30102 I2C logic level** | Power ONLY the MAX30102 board from 3.3 V and GND (ESP32 USB powered, nothing else on SDA/SCL). Measure the voltage between **SDA and GND**, then **SCL and GND** with a multimeter | **About 3.3 V = OK.** About **1.8 V = problem** (see below) |
| OLED address | Back of the board may say 0x78/0x7A (that is 0x3C/0x3D in 7-bit form) | Confirm with the I2C scanner |
| I2C addresses | Run `firmware/esp32/tests/i2c_scanner` with each board alone, then all together | 0x3C (or 0x3D) OLED, 0x57 MAX30102, 0x68 (or 0x69) MPU6050 |
| LED resistors | Measure each resistor (section 5) | Between 100 Ω and 1 kΩ |

### The MAX30102 1.8 V pull-up problem
Many cheap purple MAX30102 boards pull SDA and SCL up to **1.8 V** (the sensor's own logic supply). The ESP32 needs a "high" of at least about 2.5 V (0.75 x 3.3 V) to read a 1 reliably, so the bus may fail or be unreliable.
If you measured ~1.8 V:
1. Look for a **solder jumper** on the board that selects 1.8 V or 3.3 V for the pull-ups (some boards have a 3-pad jumper). Move it to 3.3 V.
2. If there is no jumper: the OLED and GY-521 boards usually already have 3.3 V pull-ups. Removing the MAX30102 board's own I2C pull-up resistors lets the 3.3 V pull-ups of the other boards work. (Ask your EEE lab instructor before desoldering.)
3. Only if neither is possible: use a **bidirectional I2C level converter** (BSS138 type) between the MAX30102 and the bus.
Do **not** connect 1.8 V pull-ups and 3.3 V pull-ups together without checking: current then flows into the 1.8 V regulator.

### Too many pull-ups?
Each board's pull-ups are in parallel. Three boards with 4.7 kΩ each give about 1.6 kΩ, which needs about 2 mA to pull low. That is within the I2C limit (3 mA), so it is normally fine. If the scanner works with each board alone but fails with all three, this is one thing to look at.

## 2. Pin plan (ESP32 DevKit V1)

| Part | Part pin | ESP32 pin | Voltage | Purpose | Caution |
|---|---|---|---|---|---|
| All modules | VCC / VIN / 3.3v | **3V3** | 3.3 V | Power | **Never 5 V (VIN pin) to a module whose data pins go to the ESP32** |
| All modules | GND | **GND** | 0 V | Common ground | Every GND must be connected together |
| OLED, MAX30102, MPU6050 | SDA | **GPIO 21** | 3.3 V logic | I2C data (shared) | Check MAX30102 pull-up voltage first |
| OLED, MAX30102, MPU6050 | SCL | **GPIO 22** | 3.3 V logic | I2C clock (shared) | |
| MPU6050 | INT | **GPIO 23** | 3.3 V logic | Data-ready signal (checked by the test sketch) | |
| MPU6050 | AD0 | not connected (or GND) | - | Address 0x68 | If HIGH, address becomes 0x69: change `ADDR_MPU6050` |
| MPU6050 | XDA, XCL | not connected | - | Auxiliary bus | |
| MAX30102 | INT, IRD, RD | not connected | - | Not used | |
| AD8232 | OUTPUT | **GPIO 34** | 0-3.3 V analog | ECG signal | Input-only pin, ADC1 |
| AD8232 | LO+ | **GPIO 32** | 3.3 V logic | HIGH = a pad is off | |
| AD8232 | LO- | **GPIO 33** | 3.3 V logic | HIGH = a pad is off | |
| AD8232 | SDN | not connected | - | Shutdown (module stays on) | |
| Green LED | anode (long leg) via resistor | **GPIO 25** | 3.3 V | ACCEPT_READING | Own resistor |
| Blue LED | anode via resistor | **GPIO 26** | 3.3 V | KEEP_STILL | Own resistor |
| Red LED 1 | anode via resistor | **GPIO 27** | 3.3 V | REPOSITION_SENSOR | Own resistor |
| Red LED 2 | anode via resistor | **GPIO 13** | 3.3 V | REPEAT_MEASUREMENT | Own resistor |
| All LEDs | cathode (short leg, flat side) | GND | 0 V | | |
| Switch 1 | one leg | **GPIO 18** | - | Start / confirm / next page | Other leg to GND, `INPUT_PULLUP` |
| Switch 2 | one leg | **GPIO 19** | - | Reset / cancel | Other leg to GND, `INPUT_PULLUP` |

Only 4 LEDs are used because there are 4 resistors. The other 3 LEDs stay unused (never connect an LED without a resistor).

### Why these pins are safe
* **Strapping pins** (GPIO 0, 2, 5, 12, 15) decide how the ESP32 boots. A sensor pulling one of them the wrong way can stop the board from booting or uploading. None of them is used (GPIO 2 is only used by the blink test, for the on-board LED).
* **Flash pins** (GPIO 6-11) connect to the ESP32's own flash memory. Never use them. None is used.
* **GPIO 34-39 are input-only**: they have no output driver and no internal pull-up. That is fine for the ECG signal, which we only read.
* **Why ADC1 for the ECG:** the ESP32 has two ADCs. **ADC2 is used by the Wi-Fi driver**, so `analogRead()` on an ADC2 pin fails or gives wrong values while Wi-Fi is on. GPIO 34 belongs to **ADC1**, which works with Wi-Fi on.
* GPIO 32/33 are also ADC1 pins, but here they are used as simple digital inputs.

## 3. Breadboard layout (top view, one suggestion)

```
 830-point breadboard
 +-------------------------------------------------------------------------+
 | (+) rail = 3V3 from ESP32 ............................................. |
 | (-) rail = GND from ESP32 ............................................. |
 |                                                                         |
 |  [ ESP32 DevKit V1 straddling the middle gap, USB facing the edge ]     |
 |   left row: 3V3 GND 15 2 4 16 17 5 18 19 21 RX TX 22 23                 |
 |   right row: VIN GND 13 12 14 27 26 25 33 32 35 34 VN VP EN            |
 |                                                                         |
 |  [OLED]  [MAX30102]  [GY-521]      <- I2C modules in a row, each:       |
 |   VCC->(+) GND->(-) SDA->bus row A  SCL->bus row B                      |
 |   bus row A -> GPIO21     bus row B -> GPIO22                           |
 |                                                                         |
 |  [AD8232] 3.3v->(+) GND->(-) OUTPUT->34 LO+->32 LO-->33                 |
 |                                                                         |
 |  GPIO25 -[R]- >|green  -(-)    GPIO26 -[R]- >|blue -(-)                 |
 |  GPIO27 -[R]- >|red    -(-)    GPIO13 -[R]- >|red  -(-)                 |
 |  GPIO18 -[SW1]-(-)              GPIO19 -[SW2]-(-)                        |
 | (+) rail .............................................................. |
 | (-) rail .............................................................. |
 +-------------------------------------------------------------------------+
```
Pin order on DevKit V1 boards varies between sellers: **use the labels printed on your board**. Many DevKit boards are so wide that only one row of holes is free on one side; if so, place the ESP32 at the end of the breadboard or use two breadboard halves. Place the MAX30102 where a finger can rest on it with the hand on the table, and keep its wires short.

## 4. Pre-power checklist (tick every line, every time you change wiring)

- [ ] USB cable unplugged while wiring.
- [ ] Every module's VCC goes to **3V3**, none to VIN/5V.
- [ ] All GNDs on the same (-) rail, rail connected to an ESP32 GND pin.
- [ ] No wire between 3V3 and GND (measure resistance 3V3-GND with the multimeter: it must **not** be close to 0 Ω).
- [ ] SDA = GPIO21, SCL = GPIO22 on every I2C module (not swapped).
- [ ] MAX30102 pull-up voltage checked (section 1).
- [ ] AD8232 OUTPUT on GPIO34 (not on an ADC2 pin).
- [ ] Each LED has its own resistor; long leg towards the GPIO.
- [ ] Switches connect the GPIO to **GND** (not to 3V3).
- [ ] No ECG pads on anyone while USB is connected.
After powering: the ESP32 power LED lights, nothing gets warm (touch each module gently after 10 s). If anything gets hot: unplug at once and recheck.

## 5. LED resistors

**Measure a resistor:** set the multimeter to Ω (200 Ω-20 kΩ range), touch one probe to each leg (do not hold both legs with your fingers, your body adds resistance), read the value. Colour bands: e.g. red-red-brown = 220 Ω, orange-orange-brown = 330 Ω, brown-black-red = 1 kΩ.

**Pick a safe value:** the GPIO gives 3.3 V. An LED drops about 2.0 V (red) or about 3.0 V (blue/green).
Current I = (3.3 V - LED voltage) / R. Keep I at or below about 10 mA per pin.
* Red: (3.3 - 2.0) / 220 Ω = 6 mA -> good. Minimum: (3.3 - 2.0)/0.010 = 130 Ω.
* Blue/green: (3.3 - 3.0) / 100 Ω = 3 mA -> visible but dim; with 220 Ω only ~1.4 mA (dim).
* So: put the **smallest** resistors (100-150 Ω) on the blue and green LEDs, and 220-330 Ω on the red ones.
* Anything between **100 Ω and 1 kΩ is safe** for all four LEDs (above 1 kΩ they may be too dim). An **unmarked** resistor: measure it; if you cannot measure it, do not use it.

## 6. ECG pad placement (3 leads)

Typical AD8232 cable colours: **red = RA** (right arm), **yellow = LA** (left arm), **green = RL** (right leg, reference). Colours can differ: check your cable's labels.
* Chest placement (clearer signal): RA below the right collarbone, LA below the left collarbone, RL on the lower right abdomen.
* Arm placement (easier, more modest): RA inside right wrist, LA inside left wrist, RL inside right ankle or lower right forearm.
Clean the skin with water (no lotion), use **fresh** pads, sit still and relaxed, keep the cables from swinging.

## 7. Blood pressure

PulseGuard does **not** show blood pressure. The MAX30102 only measures light reflected from the fingertip. Blood pressure cannot be measured reliably from that without a cuff-based calibration for each person and a validated method; cuffless estimates from hobby sensors are not accurate enough and could mislead. So we leave it out on purpose.
