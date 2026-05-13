"""
create_shortcut.py
Run this once to create a ThermoLog desktop shortcut.
"""

import os
import sys
from pathlib import Path


def create_shortcut():
    try:
        import win32com.client
    except ImportError:
        print("pywin32 not installed. Installing...")
        os.system(f'"{sys.executable}" -m pip install pywin32')
        import win32com.client

    # Paths
    app_dir = Path(__file__).parent.resolve()
    main_script = app_dir / "main.py"

    # Use pythonw.exe so no console window appears
    python_exe = Path(sys.executable)
    pythonw = python_exe.parent / "pythonw.exe"
    if not pythonw.exists():
        pythonw = python_exe  # fallback to python.exe

    # Resolve actual Desktop path (handles OneDrive-redirected desktops)
    import winreg
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                         r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders")
    desktop = Path(winreg.QueryValueEx(key, "Desktop")[0])
    shortcut_path = desktop / "ThermoLog.lnk"

    shell = win32com.client.Dispatch("WScript.Shell")
    shortcut = shell.CreateShortcut(str(shortcut_path))
    shortcut.TargetPath = str(pythonw)
    shortcut.Arguments = f'"{main_script}"'
    shortcut.WorkingDirectory = str(app_dir)
    shortcut.Description = "ThermoLog — LabJack U3 Thermocouple Logger"

    # Set custom icon — place your .ico file in the app folder and update this name
    icon_path = app_dir / "icon.ico"
    if icon_path.exists():
        shortcut.IconLocation = str(icon_path)

    shortcut.Save()

    print(f"Shortcut created: {shortcut_path}")


if __name__ == "__main__":
    create_shortcut()
