#!/usr/bin/env python3
"""
ThermoLog - LabJack U3 Thermocouple Data Logger
Main entry point
"""

import sys
from ui.main_window import MainWindow

try:
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import Qt
except ImportError:
    print("PyQt5 is required. Install with: pip install PyQt5")
    sys.exit(1)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ThermoLog")
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
