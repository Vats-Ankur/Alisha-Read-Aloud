; Inno Setup script for ALISHA Read-a-Loud (per-user install, no administrator rights).
; Build dist\Alisha_read_a_loud first (tools\build_exe.ps1), then:
;   "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" installer\alisha.iss
; Output: dist\ALISHA-Read-a-Loud-Setup-<version>.exe
; Sign Alisha_read_a_loud.exe, AlishaOfficeAddin.dll and the setup .exe before publishing: Windows Smart App Control
; blocks unsigned programs.

#define AppName "ALISHA Read-a-Loud"
#define AppVersion "0.2.0"
#define AppExe "Alisha_read_a_loud.exe"

[Setup]
AppId={{3F6A2C1B-9D4E-4A7F-B2C8-5E1D0A9F7C33}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=ALISHA Read-a-Loud contributors
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=ALISHA-Read-a-Loud-Setup-{#AppVersion}
SetupIconFile=..\assets\alisha.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
CloseApplications=yes

[Tasks]
Name: "autostart"; Description: "Start Alisha when I sign in to Windows"; Flags: checkedonce
Name: "explorer"; Description: "Add ""ALISHA Read-a-Loud"" to the File Explorer menu and the Word/Outlook add-in"; Flags: checkedonce
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\Alisha_read_a_loud\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Browser extension files"; Filename: "{app}\browser-extension"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "powershell.exe"; \
  Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\register_windows.ps1"" -Exe ""{app}\{#AppExe}"" {code:AutostartSwitch}"; \
  Flags: runhidden waituntilterminated; Tasks: explorer; StatusMsg: "Registering the File Explorer menu and Office add-in..."
Filename: "{app}\{#AppExe}"; Description: "Start {#AppName} now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "powershell.exe"; \
  Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\register_windows.ps1"" -Unregister"; \
  Flags: runhidden waituntilterminated; RunOnceId: "AlishaUnregister"

[Registry]
; Start with Windows when chosen and the Explorer task was skipped (the script handles it otherwise).
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; \
  ValueData: """{app}\{#AppExe}"""; Flags: uninsdeletevalue; Tasks: autostart and not explorer

[Code]
function AutostartSwitch(Param: String): String;
begin
  if WizardIsTaskSelected('autostart') then Result := '-Autostart' else Result := '';
end;
