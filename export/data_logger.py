"""
export/data_logger.py
Handles writing collected data to CSV and Excel files.
Records contain: elapsed, timestamp, channels {0..3: {voltage, scaled, units}}
"""

import csv
from datetime import datetime


def get_default_filename(ext="csv"):
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"thermolog_{ts}.{ext}"


def _channel_values(record, unit):
    """Return (display_value, unit_label) for each channel in a record."""
    result = {}
    for ch, ch_data in record["channels"].items():
        if ch_data["units"] == "°C":
            result[ch] = (convert_temp(ch_data["scaled"], unit),
                          {"C": "°C", "F": "°F", "K": "K"}[unit])
        else:
            result[ch] = (ch_data["scaled"], ch_data["units"])
    return result


TC_CHANNELS = [0, 1, 2]  # thermocouple channels included in CSV export


def export_csv(records, filepath, unit="C"):
    if not records:
        return False

    unit_label = {"C": "°C", "F": "°F", "K": "K"}[unit]
    headers = ["Elapsed (s)"] + [f"AIN{ch} ({unit_label})" for ch in TC_CHANNELS]

    with open(filepath, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for r in records:
            row = [f"{r['elapsed']:.3f}"]
            for ch in TC_CHANNELS:
                val = convert_temp(r["channels"][ch]["scaled"], unit)
                row.append(f"{val:.4f}")
            writer.writerow(row)
    return True


def export_excel(records, filepath, unit="C"):
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise ImportError("openpyxl required: pip install openpyxl")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ThermoLog Data"

    header_fill = PatternFill("solid", fgColor="1A1A2E")
    header_font = Font(bold=True, color="E94560")

    ch_values = _channel_values(records[0], unit)
    headers = ["Elapsed (s)", "Timestamp"]
    for ch in sorted(ch_values):
        _, unit_label = ch_values[ch]
        headers += [f"AIN{ch} ({unit_label})", f"AIN{ch} Voltage (V)"]

    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for row_idx, r in enumerate(records, 2):
        ts = datetime.fromtimestamp(r["timestamp"]).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        col = 1
        ws.cell(row=row_idx, column=col, value=round(r["elapsed"], 3)); col += 1
        ws.cell(row=row_idx, column=col, value=ts); col += 1
        ch_vals = _channel_values(r, unit)
        for ch in sorted(ch_vals):
            val, _ = ch_vals[ch]
            ws.cell(row=row_idx, column=col, value=round(val, 4)); col += 1
            ws.cell(row=row_idx, column=col,
                    value=round(r["channels"][ch]["voltage"], 6)); col += 1

    for col in range(1, len(headers) + 1):
        max_len = max(
            len(str(ws.cell(row=r, column=col).value or ""))
            for r in range(1, ws.max_row + 1)
        )
        ws.column_dimensions[get_column_letter(col)].width = max_len + 4

    wb.save(filepath)
    return True


def convert_temp(temp_c, unit):
    if unit == "F":
        return temp_c * 9 / 5 + 32
    elif unit == "K":
        return temp_c + 273.15
    return temp_c
