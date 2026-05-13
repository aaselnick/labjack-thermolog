"""
daq/labjack_reader.py
Handles LabJack U3 connection and polling in a background thread.
Reads all 4 analog input channels (AIN0-AIN3) simultaneously.
Falls back to simulation mode if no device is connected.
"""

import time
import math
import queue
import threading
import random

# ── NIST K-type thermocouple polynomials ────────────────────────────────────
# Source: labjack/LabJackPython ktypeExample.py
# Converts between millivolts (EMF) and degrees C

_VTT1 = (0.0E0, 2.5173462E1, -1.1662878E0, -1.0833638E0,
          -8.977354E-1, -3.7342377E-1, -8.6632643E-2,
          -1.0450598E-2, -5.1920577E-4)

_VTT2 = (0.0E0, 2.508355E1, 7.860106E-2, -2.503131E-1,
          8.31527E-2, -1.228034E-2, 9.804036E-4, -4.41303E-5,
          1.057734E-6, -1.052755E-8)

_VTT3 = (-1.318058E2, 4.830222E1, -1.646031E0, 5.464731E-2,
          -9.650715E-4, 8.802193E-6, -3.11081E-8)

_TVT1 = (0.0E0, 0.39450128E-1, 0.236223736E-4, -0.328589068E-6,
          -0.499048288E-8, -0.675090592E-10, -0.574103274E-12,
          -0.310888729E-14, -0.104516094E-16, -0.198892669E-19,
          -0.163226975E-22)

_TVT2_COEFFS = (-0.176004137E-1, 0.38921205E-1, 0.1855877E-4,
                -0.994575929E-7, 0.318409457E-9, -0.560728449E-12,
                0.560750591E-15, -0.3202072E-18, 0.971511472E-22,
                -0.121047213E-25)
_TVT2_EXT = (0.1185976E0, -0.1183432E-3, 0.1269686E3)


def _poly(coeffs, x):
    tot, y = 0.0, 1.0
    for a in coeffs:
        tot += y * a
        y *= x
    return tot


def _temp_c_to_mvolts(temp_c):
    if temp_c < 0:
        return _poly(_TVT1, temp_c)
    a0, a1, a2 = _TVT2_EXT
    return _poly(_TVT2_COEFFS, temp_c) + a0 * math.exp(a1 * (temp_c - a2) ** 2)


def ktype(tc_mvolts, cj_temp_c):
    """
    Convert K-type thermocouple voltage to temperature using NIST polynomials.

    tc_mvolts  : thermocouple EMF in millivolts  (V * 1000)
    cj_temp_c  : cold-junction temperature in °C (from device internal sensor)
    Returns    : thermocouple temperature in °C
    """
    total_mv = tc_mvolts + _temp_c_to_mvolts(cj_temp_c)
    if total_mv < -5.891 or total_mv > 54.886:
        raise ValueError(f"K-type out of range: {total_mv:.3f} mV")
    if total_mv < 0:
        coeffs = _VTT1
    elif total_mv < 20.644:
        coeffs = _VTT2
    else:
        coeffs = _VTT3
    return _poly(coeffs, total_mv)

ACTIVE_CHANNELS = [0, 1, 2, 4]


class DAQThread(threading.Thread):
    """
    Background thread that reads all AIN channels from the LabJack U3.
    Puts sample dicts into a queue each interval.
    If no LabJack is found, runs in simulation mode.
    """

    def __init__(self, data_queue, config):
        super().__init__(daemon=True)
        self.queue = data_queue
        # config: {"channels": {0: {slope, offset, units}, ...}, "sample_rate": N}
        self.config = config
        self.running = False
        self.paused = False
        self._start_time = None
        self.device = None
        self.sim_mode = False
        self.connect_error = None

    def _connect(self):
        """Attempt to connect to a real LabJack U3."""
        try:
            import u3
        except ImportError:
            self.sim_mode = True
            self.connect_error = (
                "LabJackPython not installed — run: pip install LabJackPython"
            )
            return False

        try:
            self.device = u3.U3()
            self.device.getCalibrationData()
            # FIOAnalog=0x1F sets FIO0-FIO4 as analog inputs (bitmask, 1=analog)
            self.device.configIO(FIOAnalog=0x1F)
            self.sim_mode = False
            self.connect_error = None
            return True
        except Exception as e:
            self.sim_mode = True
            self.connect_error = f"LabJack U3 not found: {e}"
            return False

    def _read_cold_junction(self):
        """Return cold junction temperature in °C from AIN4 (LM34 sensor).
        LM34: 10 mV/°F → voltage * 100 = °F → convert to °C."""
        if self.sim_mode:
            return 25.0
        volts = self.device.getAIN(4)
        temp_f = volts * 100.0
        return (temp_f - 32.0) * 5.0 / 9.0

    def _read_all_voltages(self):
        """Return a dict of voltages keyed by AIN channel number."""
        if self.sim_mode:
            return self._simulate_voltages()
        return {ch: self.device.getAIN(ch) for ch in ACTIVE_CHANNELS}

    def _simulate_voltages(self):
        """Simulate independent heating curves for each active channel."""
        elapsed = time.time() - self._start_time
        results = {}
        for i, ch in enumerate(ACTIVE_CHANNELS):
            tau = 20 + i * 8
            base = 0.4 + (i * 0.15) + 1.5 * (1 - math.exp(-elapsed / tau))
            noise = random.gauss(0, 0.005)
            results[ch] = base + noise
        return results

    def _scale(self, channel, voltage, cj_temp_c):
        """Apply the per-channel scaling formula to convert voltage to temperature."""
        formula = self.config.get("formulas", {}).get(channel, "ktype((V - 0.4) / 51 * 1000, CJ)")
        return float(eval(formula, {"__builtins__": {}},
                          {"V": voltage, "CJ": cj_temp_c, "ktype": ktype,
                           "math": math, "exp": math.exp, "log": math.log,
                           "sqrt": math.sqrt, "abs": abs, "pow": pow}))

    def run(self):
        connected = self._connect()
        self._start_time = time.time()
        self.running = True

        self.queue.put({
            "connect_ok": connected,
            "connect_error": self.connect_error,
            "sim": self.sim_mode,
        })

        interval = 1.0 / self.config.get("sample_rate", 2)

        while self.running:
            if not self.paused:
                try:
                    cj_temp_c = self._read_cold_junction()
                    voltages = self._read_all_voltages()
                    elapsed = time.time() - self._start_time
                    channels = {}
                    for ch, voltage in voltages.items():
                        channels[ch] = {
                            "voltage": voltage,
                            "scaled": self._scale(ch, voltage, cj_temp_c),
                            "units": "°C",
                        }
                    self.queue.put({
                        "timestamp": time.time(),
                        "elapsed": elapsed,
                        "channels": channels,
                        "sim": self.sim_mode,
                    })
                except Exception as e:
                    print(f"[DAQ error] {e}")
                    self.queue.put({"error": str(e)})

            time.sleep(interval)

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def stop(self):
        self.running = False
        if self.device and not self.sim_mode:
            try:
                self.device.close()
            except Exception:
                pass
