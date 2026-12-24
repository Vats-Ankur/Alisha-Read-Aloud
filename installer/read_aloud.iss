; Inno Setup script for Read Aloud (per-user install, no administrator rights).
; Build dist\Read_Aloud first (tools\build_exe.ps1), then:
;   "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" installer\read_aloud.iss
; Output: dist\Read-Aloud-Setup-<version>.exe
; Sign Read_Aloud.exe, ReadAloudOfficeAddin.dll and the setup .exe before publishing: Windows Smart App Control
; blocks unsigned programs.

#define AppName "Read Aloud"
; The version comes from read_aloud/__init__.py: ISCC /DAppVersion=<version> (the release build passes it).
#ifndef AppVersion
  #define AppVersion "0.2.3"
#endif
#define AppPublisher "Ankur Vats"
#define AppExe "Read_Aloud.exe"

[Setup]
AppId={{3F6A2C1B-9D4E-4A7F-B2C8-5E1D0A9F7C33}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL=https://github.com/Vats-Ankur/Read-Aloud
AppCopyright=Copyright (C) 2026 {#AppPublisher}
VersionInfoCompany={#AppPublisher}
VersionInfoCopyright=Copyright (C) 2026 {#AppPublisher}. GPL-3.0.
VersionInfoDescription={#AppName} Setup
VersionInfoProductName={#AppName}
VersionInfoProductTextVersion={#AppVersion}
VersionInfoTextVersion={#AppVersion}
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Read-Aloud-Setup-{#AppVersion}
SetupIconFile=..\assets\read_aloud.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
CloseApplications=yes

[Tasks]
Name: "autostart"; Description: "Start Read Aloud when I sign in to Windows"; Flags: checkedonce
Name: "explorer"; Description: "Add ""Read Aloud"" to the File Explorer menu and the Word/Outlook add-in"; Flags: checkedonce
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\Read_Aloud\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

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
  Flags: runhidden waituntilterminated; RunOnceId: "ReadAloudUnregister"

[Registry]
; Start with Windows when chosen and the Explorer task was skipped (the script handles it otherwise).
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; \
  ValueData: """{app}\{#AppExe}"""; Flags: uninsdeletevalue; Tasks: autostart and not explorer

[Code]
function AutostartSwitch(Param: String): String;
begin
  if WizardIsTaskSelected('autostart') then Result := '-Autostart' else Result := '';
end;
