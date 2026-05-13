# ThermoLog — LabJack U3 Thermocouple Logger

A clean, modern GUI replacement for LJLogUD for logging thermocouple
data with a LabJack U3 in transient heat transfer calorimetry experiments.

---

## Setup

### 1. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 2. Install LabJack drivers

Download the LabJack U3 driver from:
https://labjack.com/support/software/installers/ud

Then install the Python library:
```bash
pip install LabJackPython
```

### 3. Run the app

```bash
python main.py
```

> **Note:** If no LabJack U3 is connected, the app automatically enters
> **Simulation Mode** — a realistic heating curve is generated so you can
> test the interface without hardware.

---

## Wiring

Connect your thermocouple amplifier output to an AIN channel on the U3.
Select the matching channel and amplifier type in the sidebar before starting.

| Amplifier | Conversion Used               |
|-----------|-------------------------------|
| AD8495    | `T = (Vout - 1.25) / 0.005`  |
| MCP9700   | `T = (Vout - 0.5) / 0.01`   |
| LM35      | `T = Vout / 0.01`            |
| MAX31855  | `T = Vout / 0.041`           |

You can apply a fixed temperature offset to compensate for calibration drift.

---

## Features

- **Live scrolling plot** — configurable time window (10s – 3600s)
- **Stat cards** — current, min, max temperature + elapsed time + sample count
- **Unit switching** — °C, °F, or K at any time
- **Sample rate control** — 1–50 Hz
- **One-click CSV export** with timestamps
- **Excel export** (requires `openpyxl`)
- **Simulation mode** — works without hardware for testing
- **Dark scientific UI** — easy on the eyes in the lab

---

## File Structure

```
labjack_app/
├── main.py                 # Entry point
├── requirements.txt
├── ui/
│   ├── main_window.py      # Main GUI
│   └── live_plot.py        # pyqtgraph / matplotlib plot widget
├── daq/
│   └── labjack_reader.py   # DAQ thread + voltage→temp conversion
└── export/
    └── data_logger.py      # CSV + Excel writer
```
