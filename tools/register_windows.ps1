<#
Register Read Aloud with Windows for the current user (no administrator rights needed):
  * File Explorer: right-click a .txt, .md, .docx or .pdf file > "Read Aloud"
    (on Windows 11 it is under "Show more options")
  * Word and classic Outlook: the desktop add-in (right-click "Read Aloud" and a "Read Aloud" ribbon group)
  * The launch command the add-in uses to start Read Aloud when it is not running
  * Optional: start Read Aloud when you sign in to Windows (-Autostart)

Usage:
  powershell -ExecutionPolicy Bypass -File tools\register_windows.ps1              # from a source checkout
  powershell -ExecutionPolicy Bypass -File tools\register_windows.ps1 -Exe "C:\...\Read_Aloud.exe"
  powershell -ExecutionPolicy Bypass -File tools\register_windows.ps1 -Unregister
Close Word and Outlook first: they load add-ins when they start.
#>
param(
    [string]$Exe,
    [string]$AddinDll,
    [switch]$Autostart,
    [switch]$Unregister
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

$Clsid = '{5B0C4E1A-7D2F-4C8B-9A31-6E2D8F4A1C55}'
$ProgId = 'ReadAloud.OfficeAddin'
$AppKey = 'HKCU:\Software\Read Aloud'
# Names used before 0.2.2; their entries are removed so nothing appears twice.
$LegacyAppKeys = 'HKCU:\Software\ALISHA Read-a-Loud', 'HKCU:\Software\Alisha Read Aloud'
$LegacyVerb = 'AlishaDictate'
$LegacyProgId = 'Alisha.OfficeAddin'
$LegacyRunName = 'Alisha Read Aloud'
$Extensions = '.txt', '.md', '.docx', '.pdf'
$OfficeApps = 'Word', 'Outlook'
$RunKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'

function Remove-KeyIfPresent([string]$Path) {
    if (Test-Path -LiteralPath $Path) { Remove-Item -LiteralPath $Path -Recurse -Force }
}

function Set-Default([string]$Path, [string]$Value) {
    New-Item -Path $Path -Force | Out-Null
    Set-ItemProperty -LiteralPath $Path -Name '(default)' -Value $Value
}

function Remove-LegacyEntries {
    foreach ($key in $LegacyAppKeys) { Remove-KeyIfPresent $key }
    foreach ($ext in $Extensions) { Remove-KeyIfPresent "HKCU:\Software\Classes\SystemFileAssociations\$ext\shell\$LegacyVerb" }
    foreach ($app in $OfficeApps) { Remove-KeyIfPresent "HKCU:\Software\Microsoft\Office\$app\Addins\$LegacyProgId" }
    Remove-KeyIfPresent "HKCU:\Software\Classes\$LegacyProgId"
    if (Get-ItemProperty -LiteralPath $RunKey -Name $LegacyRunName -ErrorAction SilentlyContinue) {
        Remove-ItemProperty -LiteralPath $RunKey -Name $LegacyRunName
        $script:Autostart = $true   # keep "start when I sign in" on under the new name
    }
}

Remove-LegacyEntries
if ($Unregister) {
    foreach ($ext in $Extensions) { Remove-KeyIfPresent "HKCU:\Software\Classes\SystemFileAssociations\$ext\shell\ReadAloudMenu" }
    foreach ($app in $OfficeApps) { Remove-KeyIfPresent "HKCU:\Software\Microsoft\Office\$app\Addins\$ProgId" }
    Remove-KeyIfPresent "HKCU:\Software\Classes\CLSID\$Clsid"
    Remove-KeyIfPresent "HKCU:\Software\Classes\$ProgId"
    Remove-KeyIfPresent $AppKey
    if (Get-ItemProperty -LiteralPath $RunKey -Name 'Read Aloud' -ErrorAction SilentlyContinue) {
        Remove-ItemProperty -LiteralPath $RunKey -Name 'Read Aloud'
    }
    Write-Output 'Read Aloud has been unregistered.'
    return
}

# --- How to start Read Aloud -------------------------------------------------------------
if ($Exe) {
    $Exe = (Resolve-Path -LiteralPath $Exe).Path
    $launchExe, $launchArgs, $launchDir = $Exe, '', (Split-Path -Parent $Exe)
    $readCommand = "`"$Exe`" --read-file `"%1`""
    $icon = "`"$Exe`",0"
} else {
    $pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
    if (-not (Test-Path -LiteralPath $pythonw)) { throw "No virtual environment found at $pythonw. Create it first (see README)." }
    $launcher = Join-Path $root 'run_read_aloud.pyw'
    $launchExe, $launchArgs, $launchDir = $pythonw, "`"$launcher`"", $root
    $readCommand = "`"$pythonw`" `"$launcher`" --read-file `"%1`""
    $icon = Join-Path $root 'assets\read_aloud.ico'
}
New-Item -Path $AppKey -Force | Out-Null
Set-ItemProperty -LiteralPath $AppKey -Name LaunchExe -Value $launchExe
Set-ItemProperty -LiteralPath $AppKey -Name LaunchArgs -Value $launchArgs
Set-ItemProperty -LiteralPath $AppKey -Name LaunchDir -Value $launchDir
New-ItemProperty -LiteralPath $AppKey -Name BridgePort -Value 47821 -PropertyType DWord -Force | Out-Null

# --- File Explorer menu ------------------------------------------------------------------
foreach ($ext in $Extensions) {
    $verb = "HKCU:\Software\Classes\SystemFileAssociations\$ext\shell\ReadAloudMenu"
    Set-Default $verb 'Read Aloud'
    Set-ItemProperty -LiteralPath $verb -Name Icon -Value $icon
    Set-Default "$verb\command" $readCommand
}

# --- Word / Outlook desktop add-in (per-user COM registration) -----------------------------
if (-not $AddinDll) {
    $AddinDll = if ($Exe) { Join-Path (Split-Path -Parent $Exe) 'ReadAloudOfficeAddin.dll' } else { Join-Path $root 'dist\office-desktop\ReadAloudOfficeAddin.dll' }
}
if (Test-Path -LiteralPath $AddinDll) {
    $AddinDll = (Resolve-Path -LiteralPath $AddinDll).Path
    $clsKey = "HKCU:\Software\Classes\CLSID\$Clsid"
    Set-Default $clsKey 'Read Aloud Office add-in'
    Set-Default "$clsKey\ProgId" $ProgId
    Set-Default "$clsKey\Implemented Categories\{62C8FE65-4EBB-45e7-B440-6E39B2CDBF29}" ''
    $inproc = "$clsKey\InprocServer32"
    Set-Default $inproc 'mscoree.dll'
    $values = @{
        ThreadingModel = 'Both'; Class = 'ReadAloud.OfficeAddin.Connect'
        Assembly = 'ReadAloudOfficeAddin, Version=0.2.0.0, Culture=neutral, PublicKeyToken=null'
        RuntimeVersion = 'v4.0.30319'; CodeBase = ([Uri]$AddinDll).AbsoluteUri
    }
    foreach ($k in $values.Keys) { Set-ItemProperty -LiteralPath $inproc -Name $k -Value $values[$k] }
    Set-Default "HKCU:\Software\Classes\$ProgId\CLSID" $Clsid
    foreach ($app in $OfficeApps) {
        $addin = "HKCU:\Software\Microsoft\Office\$app\Addins\$ProgId"
        New-Item -Path $addin -Force | Out-Null
        Set-ItemProperty -LiteralPath $addin -Name FriendlyName -Value 'Read Aloud'
        Set-ItemProperty -LiteralPath $addin -Name Description -Value 'Read selected text aloud'
        New-ItemProperty -LiteralPath $addin -Name LoadBehavior -Value 3 -PropertyType DWord -Force | Out-Null
    }
    $addinState = "registered for Word and Outlook ($AddinDll)"
} else {
    $addinState = "skipped: $AddinDll not found (run tools\build_office_desktop.ps1 first)"
}

# --- Start with Windows (optional) -------------------------------------------------------------
if ($Autostart) {
    Set-ItemProperty -LiteralPath $RunKey -Name 'Read Aloud' -Value "`"$launchExe`" $launchArgs".Trim()
}

Write-Output "File Explorer menu: registered for $($Extensions -join ', ')"
Write-Output "Office desktop add-in: $addinState"
Write-Output "Start with Windows: $(if ($Autostart) { 'on' } else { 'off' })"
Write-Output 'Restart Word and Outlook to load the add-in.'
