[Setup]
AppName=ThermoLog
AppVersion=1.0
AppPublisher=Widener University
DefaultDirName={autopf}\ThermoLog
DefaultGroupName=ThermoLog
OutputDir=installer
OutputBaseFilename=ThermoLog_Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern

; Require Windows 10 or later
MinVersion=10.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"

[Files]
; Main executable
Source: "C:\Temp\ThermoLog_dist\ThermoLog\ThermoLog.exe"; DestDir: "{app}"; Flags: ignoreversion
; All bundled dependencies
Source: "C:\Temp\ThermoLog_dist\ThermoLog\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Start Menu shortcut
Name: "{group}\ThermoLog"; Filename: "{app}\ThermoLog.exe"
Name: "{group}\Uninstall ThermoLog"; Filename: "{uninstallexe}"
; Desktop shortcut (only if task selected)
Name: "{autodesktop}\ThermoLog"; Filename: "{app}\ThermoLog.exe"; Tasks: desktopicon

[Run]
; Offer to launch after install
Filename: "{app}\ThermoLog.exe"; Description: "Launch ThermoLog"; Flags: nowait postinstall skipifsilent
