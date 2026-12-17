# Full system test and evaluation checklist

Fill every cell with **your own measured values**. Leave "TBD" until measured. Never estimate or copy numbers.

## A. Full system test (tick each)
- [ ] Boot screen shows all checks; Serial Monitor prints free heap and "Running".
- [ ] Each recommendation appears live on OLED, LED and dashboard: ACCEPT (still finger), KEEP STILL (move hand), REPOSITION (side of finger / torch), REPEAT (lift finger on/off).
- [ ] ECG pads removed -> OLED "ECG LEADS OFF", dashboard pads "LEADS OFF", server rule says REPOSITION_SENSOR.
- [ ] Finger removed -> OLED "NO FINGER".
- [ ] Stop the server for 10 s -> OLED "PC OFFLINE", LEDs off; restart -> backlog sent (Serial shows several POSTs, dashboard counters "buffered" increase), live screen returns.
- [ ] Turn the router/hotspot off -> "WI-FI LOST"; on again -> recovers.
- [ ] Health check end to end: form -> Switch 1 -> countdown pauses when moving -> results on OLED (4 pages, Switch 1 pages, Switch 2 closes) -> dashboard advice -> PDF downloads.
- [ ] Emergency symptom on the form -> red banner, no measurement.
- [ ] REPLAY of a real recording shows the REPLAY label.
- [ ] Dashboard works on a phone on the same Wi-Fi.

## B. Measurements to report

| What | How | Value |
|---|---|---|
| Model 1 LOSO accuracy / macro-F1: rule baseline | notebook section 4 (`model1_comparison_loso.csv`) | TBD |
| Model 1 LOSO accuracy / macro-F1: PPG-only DT | same | TBD |
| Model 1 LOSO accuracy / macro-F1: PPG + MPU6050 DT | same | TBD |
| Model 1 per-class precision / recall | notebook classification report | TBD |
| Model 2 LOSO accuracy / macro-F1 | `model2_loso.csv` | TBD |
| HR error PPG vs ECG: MAE, RMSE, bias, limits of agreement | `hr_ppg_vs_ecg.csv`, Bland-Altman plot | TBD |
| Laptop feature extraction time per window | `pc_resource_use.csv`, and `feature_ms` in `backend/data/live_log.csv` | TBD |
| Laptop inference time per window | `inference_ms` in live log | TBD |
| Wi-Fi round-trip time (ESP32 POST -> reply) | `esp32_rtt_ms` in live log: report median and 95th percentile over >= 100 windows | TBD |
| Packet loss | windows sent vs. received: `seq_gaps` and `dropped` counters on `/status`, over a 10-min run | TBD |
| ESP32 free heap / minimum free heap | `esp32_free_heap`, `esp32_min_heap` in live log | TBD |
| ESP32 flash use | Arduino IDE output after compiling: "Sketch uses ... bytes (..%)" | TBD |
| Model file sizes | `/status` or file properties of `ml/models/*.joblib` | TBD |
| Recommendation success rate (proposal) | After each non-ACCEPT recommendation in a test session, did the user's NEXT window become ACCEPT after following it? count / total | TBD |
| Power (if a USB power meter is available) | Read current at the power bank for 1 min, idle vs. running | TBD |
| Hardware cost | From **your own receipts** (table below) | TBD |

### Hardware cost table (from receipts)
| Item | Qty | Price (BDT) | Shop / date |
|---|---|---|---|
| ESP32 DevKit V1 | 1 | | |
| MAX30102 | 1 | | |
| AD8232 + pads | 1 | | |
| MPU6050 (GY-521) | 1 | | |
| SSD1306 OLED | 1 | | |
| Breadboard, wires, LEDs, resistors, switches | | | |
| Power bank, USB cable | | | |
| **Total** | | | |

## C. How to compute RTT statistics quickly (PowerShell + Python)
```powershell
.\.venv\Scripts\Activate.ps1
python -c "import pandas as pd; d=pd.read_csv('backend/data/live_log.csv'); r=d['esp32_rtt_ms'].dropna(); r=r[r>0]; print(r.describe()); print('p95', r.quantile(0.95))"
```
