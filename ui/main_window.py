"""
ui/main_window.py
Main application window for ThermoLog.
Industrial/scientific dark theme with live plot.
"""

import queue
import os
import traceback
from datetime import datetime

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox,
    QSpinBox, QGroupBox, QStatusBar, QFileDialog,
    QSizePolicy, QFrame, QMessageBox, QGridLayout,
    QAction, QMenuBar, QLineEdit, QScrollArea, QSplitter,
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QColor, QPalette, QIcon, QPixmap

from ui.live_plot import LivePlotWidget, CH_COLORS
from daq.labjack_reader import DAQThread
from export.data_logger import export_csv, export_excel, get_default_filename, convert_temp

# ── Palette — Widener University ─────────────────────────────────────────────
BG        = "#001E3C"   # dark WU blue background
SURFACE   = "#0072BC"   # WU Blue #0072BC
BORDER    = "#005A96"   # darker WU blue for borders
ACCENT    = "#FFB81C"   # Widener gold
ACCENT2   = "#005A96"   # darker WU blue for selections
TEXT      = "#F0F4FF"   # near-white
MUTED     = "#B8D4ED"   # light blue-grey
GREEN     = "#3FB950"   # status green (kept)
YELLOW    = "#FFB81C"   # Widener gold (doubles as warning)
MONO      = "Consolas, JetBrains Mono, Courier New, monospace"

DEFAULT_FORMULA = "ktype((V - 0.4) / 51 * 1000, CJ)"  # LJTick-InAmp: Gain=51, Voffset=0.4V

STYLE = f"""
QMainWindow, QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: 'Barlow SemiBold', 'Barlow', 'Segoe UI', Arial, sans-serif;
    font-weight: 600;
    font-size: 13px;
}}
QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 8px;
    font-weight: 600;
    color: {MUTED};
    font-size: 11px;
    letter-spacing: 1px;
    text-transform: uppercase;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}}
QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 4px;
    padding: 5px 8px;
    color: {TEXT};
    min-height: 28px;
}}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {ACCENT};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox::down-arrow {{
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 6px solid {MUTED};
    width: 0;
    height: 0;
}}
QComboBox QAbstractItemView {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    color: {TEXT};
    selection-background-color: {ACCENT2};
    selection-color: {TEXT};
    outline: none;
}}
QPushButton {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 5px;
    padding: 8px 16px;
    color: {TEXT};
    font-weight: 600;
    min-height: 32px;
}}
QPushButton:hover {{ border-color: {ACCENT}; color: {ACCENT}; }}
QPushButton:pressed {{ background: {ACCENT2}; }}
QPushButton:disabled {{ color: {MUTED}; border-color: {BORDER}; }}
QPushButton#startBtn {{
    background: {ACCENT};
    border-color: {ACCENT};
    color: white;
    font-size: 14px;
}}
QPushButton#startBtn:hover {{ background: #e0a000; }}
QPushButton#stopBtn {{
    background: {SURFACE};
    border-color: {YELLOW};
    color: {YELLOW};
}}
QPushButton#stopBtn:hover {{ background: {YELLOW}; color: {BG}; }}
QLabel#statValue {{
    font-family: {MONO};
    font-size: 28px;
    font-weight: 700;
    color: {ACCENT};
}}
QLabel#statLabel {{
    font-size: 10px;
    color: {MUTED};
    letter-spacing: 1px;
    text-transform: uppercase;
}}
QStatusBar {{
    background: {SURFACE};
    border-top: 1px solid {BORDER};
    color: {MUTED};
    font-size: 11px;
}}
QFrame#divider {{
    background: {BORDER};
    max-height: 1px;
}}
QMenuBar {{
    background: {SURFACE};
    border-bottom: 1px solid {BORDER};
}}
QMenuBar::item:selected {{ background: {ACCENT2}; }}
QMenu {{
    background: {SURFACE};
    border: 1px solid {BORDER};
}}
QMenu::item:selected {{ background: {ACCENT2}; }}
"""


class StatCard(QWidget):
    """A single stat display: big number + label, with optional voltage sub-line."""
    def __init__(self, label, unit="", show_voltage=False, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(2)

        self.value_label = QLabel("—")
        self.value_label.setObjectName("statValue")
        self.value_label.setAlignment(Qt.AlignCenter)

        self.unit_label = QLabel(f"{label}  {unit}")
        self.unit_label.setObjectName("statLabel")
        self.unit_label.setAlignment(Qt.AlignCenter)

        layout.addWidget(self.value_label)
        layout.addWidget(self.unit_label)

        if show_voltage:
            self.voltage_label = QLabel("— V")
            self.voltage_label.setAlignment(Qt.AlignCenter)
            self.voltage_label.setStyleSheet(
                f"font-family: {MONO}; font-size: 11px; color: {MUTED};"
            )
            layout.addWidget(self.voltage_label)
        else:
            self.voltage_label = None

        self.setStyleSheet(f"background:{SURFACE}; border:1px solid {BORDER}; border-radius:8px;")

    def set_value(self, val, fmt=".2f"):
        if val is None:
            self.value_label.setText("—")
        else:
            self.value_label.setText(f"{val:{fmt}}")

    def set_voltage(self, volts):
        if self.voltage_label is None:
            return
        if volts is None:
            self.voltage_label.setText("— V")
        else:
            self.voltage_label.setText(f"{volts:.4f} V")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ThermoLog — LabJack U3 Thermocouple Logger")
        self.setMinimumSize(1100, 720)
        self.setStyleSheet(STYLE)

        self.data_records = []
        self.data_queue = queue.Queue()
        self.daq_thread = None
        self.is_running = False
        self.current_unit = "C"
        LM34_FORMULA = "(V * 100 - 32) * 5 / 9"  # LM34 °F sensor → °C
        self.channel_formulas = {
            0: DEFAULT_FORMULA,
            1: DEFAULT_FORMULA,
            2: DEFAULT_FORMULA,
            4: LM34_FORMULA,
        }

        self._build_menu()
        self._build_ui()
        self._build_status_bar()

        # Size sidebar to its preferred width after layout is complete
        self._splitter.setSizes([
            self._splitter.widget(0).sizeHint().width(),
            self.width() - self._splitter.widget(0).sizeHint().width(),
        ])

        # Poll queue every 100ms
        self.poll_timer = QTimer()
        self.poll_timer.timeout.connect(self._poll_queue)
        self.poll_timer.start(100)

    # ── Menu ────────────────────────────────────────────────────────────────

    def _build_menu(self):
        mb = self.menuBar()

        file_menu = mb.addMenu("File")
        export_csv_act = QAction("Export CSV…", self)
        export_csv_act.triggered.connect(self._export_csv)
        export_xlsx_act = QAction("Export Excel…", self)
        export_xlsx_act.triggered.connect(self._export_excel)
        clear_act = QAction("Clear Data", self)
        clear_act.triggered.connect(self._clear_data)
        file_menu.addAction(export_csv_act)
        file_menu.addAction(export_xlsx_act)
        file_menu.addSeparator()
        file_menu.addAction(clear_act)

        help_menu = mb.addMenu("Help")
        about_act = QAction("About ThermoLog", self)
        about_act.triggered.connect(self._show_about)
        help_menu.addAction(about_act)

    # ── UI Build ────────────────────────────────────────────────────────────

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(4)
        splitter.setStyleSheet(f"""
            QSplitter::handle {{ background: {BORDER}; }}
            QSplitter::handle:hover {{ background: {ACCENT}; }}
        """)

        # Left sidebar
        sidebar = self._build_sidebar()
        splitter.addWidget(sidebar)

        # Right: plot + stats
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(16, 16, 16, 16)
        right_layout.setSpacing(12)

        # Stat cards row
        stats_row = self._build_stat_cards()
        right_layout.addLayout(stats_row)

        # Live plot
        self.plot_widget = LivePlotWidget()
        right_layout.addWidget(self.plot_widget, stretch=1)

        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)  # sidebar doesn't grow by default
        splitter.setStretchFactor(1, 1)  # plot area takes extra space
        self._splitter = splitter

        root.addWidget(splitter)

    def _build_sidebar(self):
        sidebar = QWidget()
        sidebar.setMinimumWidth(260)
        sidebar.setStyleSheet(f"background:{SURFACE};")
        outer = QVBoxLayout(sidebar)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(16)

        # Widener logo (place widener_logo.png in the app folder)
        logo_path = os.path.join(os.path.dirname(__file__), "..", "widener_logo.png")
        logo_label = QLabel()
        logo_label.setAlignment(Qt.AlignCenter)
        pixmap = QPixmap(os.path.abspath(logo_path))
        if not pixmap.isNull():
            logo_label.setPixmap(
                pixmap.scaledToWidth(180, Qt.SmoothTransformation)
            )
        else:
            # Fallback text if logo file not found
            logo_label.setText("WIDENER\nUNIVERSITY")
            logo_label.setStyleSheet(
                f"font-size:16px; font-weight:900; color:{ACCENT}; letter-spacing:3px;"
            )
        outer.addWidget(logo_label)

        title = QLabel("ThermoLog")
        title.setStyleSheet(
            f"font-size:18px; font-weight:800; color:{ACCENT}; letter-spacing:3px;"
        )
        title.setAlignment(Qt.AlignCenter)
        outer.addWidget(title)

        sub = QLabel("LabJack U3 Logger")
        sub.setStyleSheet(f"font-size:10px; color:{MUTED}; letter-spacing:2px;")
        sub.setAlignment(Qt.AlignCenter)
        outer.addWidget(sub)

        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFrameShape(QFrame.HLine)
        outer.addWidget(divider)

        # Scrollable area for all settings groups
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent;")
        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(scroll_content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        scroll.setWidget(scroll_content)
        outer.addWidget(scroll, stretch=1)

        # Per-channel scaling formulas
        scaling_group = QGroupBox("Scaling")
        scaling_layout = QVBoxLayout(scaling_group)
        scaling_layout.setSpacing(6)

        self.ch_formula_combo = QComboBox()
        self.ch_formula_combo.setStyleSheet("combobox-popup: 0;")
        self.ch_formula_combo.addItems(["Tank (AIN0)", "Shape Holder (AIN1)", "Shape (AIN2)", "AIN4 (LM34)"])
        self.ch_formula_combo.currentIndexChanged.connect(self._on_formula_channel_change)
        scaling_layout.addWidget(self.ch_formula_combo)

        ktype_btn = QPushButton("Insert K-Type NIST Formula")
        ktype_btn.clicked.connect(
            lambda: self.formula_edit.setText("ktype((V - 0.4) / 51 * 1000, CJ)")
        )
        scaling_layout.addWidget(ktype_btn)

        hint = QLabel("V = voltage (volts)  ·  CJ = cold junction (°C)")
        hint.setStyleSheet(f"color:{MUTED}; font-size:11px;")
        scaling_layout.addWidget(hint)

        self.formula_edit = QLineEdit(DEFAULT_FORMULA)
        self.formula_edit.setStyleSheet(
            f"background:{SURFACE}; border:1px solid {BORDER}; "
            f"border-radius:4px; padding:5px 8px; color:{TEXT}; "
            f"font-family: Consolas, monospace; min-height:28px;"
        )
        self.formula_edit.textChanged.connect(self._on_formula_changed)
        scaling_layout.addWidget(self.formula_edit)

        self.formula_status = QLabel("✔  Valid")
        self.formula_status.setStyleSheet(f"color:{GREEN}; font-size:11px;")
        scaling_layout.addWidget(self.formula_status)

        layout.addWidget(scaling_group)

        # Acquisition settings
        acq_group = QGroupBox("Acquisition")
        acq_layout = QGridLayout(acq_group)
        acq_layout.setSpacing(8)

        acq_layout.addWidget(QLabel("Sample Rate:"), 0, 0)
        self.rate_spin = QSpinBox()
        self.rate_spin.setRange(1, 50)
        self.rate_spin.setValue(10)
        self.rate_spin.setSuffix(" Hz")
        acq_layout.addWidget(self.rate_spin, 0, 1)

        layout.addWidget(acq_group)

        # Display settings
        disp_group = QGroupBox("Display")
        disp_layout = QGridLayout(disp_group)
        disp_layout.setSpacing(8)

        disp_layout.addWidget(QLabel("Units:"), 0, 0)
        self.unit_combo = QComboBox()
        self.unit_combo.addItems(["°C", "°F", "K"])
        self.unit_combo.currentIndexChanged.connect(self._on_unit_change)
        disp_layout.addWidget(self.unit_combo, 0, 1)

        disp_layout.addWidget(QLabel("Window (s):"), 1, 0)
        self.window_spin = QSpinBox()
        self.window_spin.setRange(10, 3600)
        self.window_spin.setValue(60)
        self.window_spin.setSuffix(" s")
        self.window_spin.valueChanged.connect(lambda v: self.plot_widget.set_window(v))
        disp_layout.addWidget(self.window_spin, 1, 1)

        layout.addWidget(disp_group)

        layout.addStretch()

        # Control buttons (always visible at the bottom, outside scroll area)
        self.start_btn = QPushButton("▶  START")
        self.start_btn.setObjectName("startBtn")
        self.start_btn.clicked.connect(self._start_acquisition)
        outer.addWidget(self.start_btn)

        self.pause_btn = QPushButton("⏸  PAUSE")
        self.pause_btn.clicked.connect(self._pause_acquisition)
        self.pause_btn.setEnabled(False)
        outer.addWidget(self.pause_btn)

        self.stop_btn = QPushButton("⏹  STOP")
        self.stop_btn.setObjectName("stopBtn")
        self.stop_btn.clicked.connect(self._stop_acquisition)
        self.stop_btn.setEnabled(False)
        outer.addWidget(self.stop_btn)

        self.export_btn = QPushButton("💾  Export CSV")
        self.export_btn.clicked.connect(self._export_csv)
        self.export_btn.setEnabled(False)
        outer.addWidget(self.export_btn)

        return sidebar

    def _build_stat_cards(self):
        row = QHBoxLayout()
        row.setSpacing(10)

        self.ch_cards = {}
        ch_labels = {0: "Tank", 1: "Shape\nHolder", 2: "Shape", 4: "AIN4\nLM34"}
        for ch in [0, 1, 2, 4]:
            label = ch_labels[ch]
            card = StatCard(label, "", show_voltage=True)
            card.setStyleSheet(
                f"background:{SURFACE}; border:2px solid {CH_COLORS[ch]}; border-radius:8px;"
            )
            self.ch_cards[ch] = card
            row.addWidget(card)

        self.card_elapsed = StatCard("ELAPSED", "s")
        row.addWidget(self.card_elapsed)

        return row

    def _build_status_bar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.sim_label = QLabel()
        self.status_bar.addPermanentWidget(self.sim_label)
        self.status_bar.showMessage("Ready — connect a LabJack U3 and press START")

    # ── Scaling ─────────────────────────────────────────────────────────────

    # Combo index → AIN channel number
    _COMBO_TO_CH = {0: 0, 1: 1, 2: 2, 3: 4}

    def _on_formula_channel_change(self, idx):
        """Load the selected channel's formula into the edit field."""
        ch = self._COMBO_TO_CH[idx]
        self.formula_edit.blockSignals(True)
        self.formula_edit.setText(self.channel_formulas[ch])
        self.formula_edit.blockSignals(False)
        self._validate_formula(self.channel_formulas[ch])

    def _on_formula_changed(self, text):
        """Save the formula for the currently selected channel and validate it."""
        ch = self._COMBO_TO_CH[self.ch_formula_combo.currentIndex()]
        self.channel_formulas[ch] = text
        self._validate_formula(text)

    def _validate_formula(self, text):
        import math
        from daq.labjack_reader import ktype
        try:
            float(eval(text, {"__builtins__": {}},
                       {"V": 1.0, "CJ": 25.0, "ktype": ktype,
                        "math": math, "exp": math.exp,
                        "log": math.log, "sqrt": math.sqrt, "abs": abs, "pow": pow}))
            self.formula_edit.setStyleSheet(
                f"background:{SURFACE}; border:1px solid {GREEN}; "
                f"border-radius:4px; padding:5px 8px; color:{TEXT}; "
                f"font-family: Consolas, monospace; min-height:28px;"
            )
            self.formula_status.setText("✔  Valid")
            self.formula_status.setStyleSheet(f"color:{GREEN}; font-size:11px;")
        except Exception as e:
            self.formula_edit.setStyleSheet(
                f"background:{SURFACE}; border:1px solid {ACCENT}; "
                f"border-radius:4px; padding:5px 8px; color:{TEXT}; "
                f"font-family: Consolas, monospace; min-height:28px;"
            )
            self.formula_status.setText(f"✘  {e}")
            self.formula_status.setStyleSheet(f"color:{ACCENT}; font-size:11px;")

    # ── Control ─────────────────────────────────────────────────────────────

    def _get_config(self):
        return {
            "formulas": {i: f or DEFAULT_FORMULA for i, f in self.channel_formulas.items()},
            "sample_rate": self.rate_spin.value(),
        }

    def _start_acquisition(self):
        if self.is_running:
            return
        self.data_records.clear()
        self.plot_widget.clear()
        self.data_queue = queue.Queue()

        config = self._get_config()
        self.daq_thread = DAQThread(self.data_queue, config)
        self.daq_thread.start()
        self.is_running = True

        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.pause_btn.setEnabled(True)
        self.export_btn.setEnabled(False)
        self.status_bar.showMessage("Acquiring data…")

    def _pause_acquisition(self):
        if not self.daq_thread:
            return
        if self.daq_thread.paused:
            self.daq_thread.resume()
            self.pause_btn.setText("⏸  PAUSE")
            self.status_bar.showMessage("Acquiring data…")
        else:
            self.daq_thread.pause()
            self.pause_btn.setText("▶  RESUME")
            self.status_bar.showMessage("Paused")

    def _stop_acquisition(self):
        if self.daq_thread:
            self.daq_thread.stop()
            self.daq_thread = None
        self.is_running = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.pause_btn.setEnabled(False)
        self.pause_btn.setText("⏸  PAUSE")
        self.export_btn.setEnabled(len(self.data_records) > 0)
        self.status_bar.showMessage(
            f"Stopped — {len(self.data_records)} samples collected"
        )

    def _clear_data(self):
        if self.is_running:
            QMessageBox.warning(self, "Warning", "Stop acquisition before clearing data.")
            return
        self.data_records.clear()
        self.plot_widget.clear()
        self.export_btn.setEnabled(False)
        for card in self.ch_cards.values():
            card.set_value(None)
            card.set_voltage(None)
        self.card_elapsed.set_value(None)
        self.status_bar.showMessage("Data cleared")

    # ── Data Polling ────────────────────────────────────────────────────────

    def _poll_queue(self):
        updated = False
        while not self.data_queue.empty():
            try:
                item = self.data_queue.get_nowait()
            except queue.Empty:
                break

            if "connect_ok" in item:
                if item["connect_ok"]:
                    self.sim_label.setText("● LIVE")
                    self.sim_label.setStyleSheet(f"color:{GREEN}; font-weight:600; padding:0 8px;")
                    self.status_bar.showMessage("LabJack U3 connected — acquiring data…")
                else:
                    self.sim_label.setText("⚠  SIMULATION MODE")
                    self.sim_label.setStyleSheet(f"color:{YELLOW}; font-weight:600; padding:0 8px;")
                    err = item.get("connect_error") or "Unknown connection error"
                    self.status_bar.showMessage(f"⚠ {err}")
                    QMessageBox.warning(
                        self, "LabJack U3 Not Found",
                        f"{err}\n\nRunning in simulation mode.\n\n"
                        "Troubleshooting:\n"
                        "• Make sure the LabJack U3 is plugged in via USB\n"
                        "• Install the LabJack driver from labjack.com/support/software\n"
                        "• Install the Python library: pip install LabJackPython"
                    )
                continue

            if "error" in item:
                self.status_bar.showMessage(f"Error: {item['error']}")
                continue

            try:
                self.data_records.append(item)

                # Update sim indicator
                if item.get("sim"):
                    self.sim_label.setText("⚠  SIMULATION MODE")
                    self.sim_label.setStyleSheet(f"color:{YELLOW}; font-weight:600; padding:0 8px;")
                else:
                    self.sim_label.setText("● LIVE")
                    self.sim_label.setStyleSheet(f"color:{GREEN}; font-weight:600; padding:0 8px;")

                # Feed plot
                unit = self._current_unit_char()
                unit_sym = {"C": "°C", "F": "°F", "K": "K"}[unit]
                values_by_channel = {
                    ch: convert_temp(ch_data["scaled"], unit)
                    for ch, ch_data in item["channels"].items()
                }
                self.plot_widget.add_points(item["elapsed"], values_by_channel, unit_sym)

                updated = True
            except Exception:
                print("[UI poll error]")
                traceback.print_exc()

        if updated and self.data_records:
            try:
                self._update_stats()
            except Exception:
                print("[_update_stats error]")
                traceback.print_exc()

    def _current_unit_char(self):
        txt = self.unit_combo.currentText()
        if "F" in txt:
            return "F"
        elif "K" in txt:
            return "K"
        return "C"

    def _update_stats(self):
        last = self.data_records[-1]
        unit = self._current_unit_char()
        unit_sym = {"C": "°C", "F": "°F", "K": "K"}[unit]

        for ch, ch_data in last["channels"].items():
            val = convert_temp(ch_data["scaled"], unit)
            self.ch_cards[ch].set_value(val)
            self.ch_cards[ch].unit_label.setText(f"AIN{ch}  {unit_sym}")
            self.ch_cards[ch].set_voltage(ch_data["voltage"])

        self.card_elapsed.set_value(last["elapsed"], fmt=".1f")

    def _on_unit_change(self):
        if self.data_records:
            self._update_stats()
            unit = self._current_unit_char()
            unit_sym = {"C": "°C", "F": "°F", "K": "K"}[unit]
            self.plot_widget.clear()
            for r in self.data_records:
                values_by_channel = {
                    ch: convert_temp(ch_data["scaled"], unit)
                    for ch, ch_data in r["channels"].items()
                }
                self.plot_widget.add_points(r["elapsed"], values_by_channel, unit_sym)

    # ── Export ──────────────────────────────────────────────────────────────

    def _export_csv(self):
        if not self.data_records:
            QMessageBox.information(self, "No Data", "No data to export yet.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", get_default_filename("csv"), "CSV Files (*.csv)"
        )
        if path:
            unit = self._current_unit_char()
            export_csv(self.data_records, path, unit)
            self.status_bar.showMessage(f"Exported {len(self.data_records)} rows → {path}")

    def _export_excel(self):
        if not self.data_records:
            QMessageBox.information(self, "No Data", "No data to export yet.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Excel", get_default_filename("xlsx"), "Excel Files (*.xlsx)"
        )
        if path:
            unit = self._current_unit_char()
            try:
                export_excel(self.data_records, path, unit)
                self.status_bar.showMessage(f"Exported → {path}")
            except ImportError:
                QMessageBox.warning(self, "Missing Library",
                                    "Install openpyxl: pip install openpyxl")

    def _show_about(self):
        QMessageBox.about(self, "About ThermoLog",
            "<b>ThermoLog</b><br>LabJack U3 Thermocouple Data Logger<br><br>"
            "Supports AD8495, MCP9700, LM35, MAX31855 amplifiers.<br>"
            "Runs in simulation mode if no device is connected.<br><br>"
            "Built with PyQt5 + pyqtgraph.")

    def closeEvent(self, event):
        if self.daq_thread:
            self.daq_thread.stop()
        event.accept()
