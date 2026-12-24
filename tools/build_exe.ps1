# Build the Windows app (dist\Read_Aloud\Read_Aloud.exe) with PyInstaller, plus everything the installer ships.
#   powershell -ExecutionPolicy Bypass -File tools\build_exe.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root '.venv\Scripts\python.exe'

& $py tools\make_icons.py
& $py tools\build_extension.py
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_office_desktop.ps1
if ($LASTEXITCODE -ne 0) { throw 'Office add-in build failed' }

# Packages that carry data files (pronunciation data, the espeak-ng library) must be collected whole.
$present = & $py -c "import importlib.util as u; print(' '.join(p for p in ('kokoro_onnx','espeakng_loader','phonemizer','language_tags','segments','csvw') if u.find_spec(p)))"
$collect = @()
foreach ($pkg in $present.Split(' ', [StringSplitOptions]::RemoveEmptyEntries)) { $collect += @('--collect-all', $pkg) }

# Windows file details (Properties > Details): product, publisher and version, from read_aloud/__init__.py.
$version = & $py -c "import read_aloud; print(read_aloud.__version__)"
$v4 = (($version.Split('.') + @('0', '0', '0', '0'))[0..3] | ForEach-Object { [int]$_ }) -join ', '
New-Item -ItemType Directory -Force build | Out-Null
$versionFile = Join-Path $root 'build\version_info.txt'
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($v4), prodvers=($v4), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Ankur Vats'),
      StringStruct('FileDescription', 'Read Aloud'),
      StringStruct('FileVersion', '$version'),
      StringStruct('InternalName', 'Read_Aloud'),
      StringStruct('LegalCopyright', 'Copyright (C) 2026 Ankur Vats. GPL-3.0.'),
      StringStruct('OriginalFilename', 'Read_Aloud.exe'),
      StringStruct('ProductName', 'Read Aloud'),
      StringStruct('ProductVersion', '$version')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@ | Set-Content -Encoding utf8 $versionFile

$ErrorActionPreference = 'Continue'   # PyInstaller logs to stderr
& $py -m PyInstaller --noconfirm --clean --windowed --name Read_Aloud `
    --icon (Join-Path $root 'assets\read_aloud.ico') --version-file $versionFile --distpath dist --workpath build\pyinstaller --specpath build `
    --add-data "$(Join-Path $root 'assets\read_aloud.ico');assets" --add-data "$(Join-Path $root 'assets\icon64.png');assets" `
    --add-data "$(Join-Path $root 'assets\icon256.png');assets" --add-data "$(Join-Path $root 'assets\icon512.png');assets" `
    --exclude-module pytest --exclude-module tkinter `
    @collect run_read_aloud.pyw
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
$ErrorActionPreference = 'Stop'

$app = Join-Path $root 'dist\Read_Aloud'
Copy-Item dist\office-desktop\ReadAloudOfficeAddin.dll $app -Force
Copy-Item assets\read_aloud.ico $app -Force
Copy-Item tools\register_windows.ps1 $app -Force
New-Item -ItemType Directory -Force (Join-Path $app 'browser-extension') | Out-Null
Copy-Item dist\read-aloud-extension-*.zip (Join-Path $app 'browser-extension') -Force
Copy-Item -Recurse -Force dist\extension-chromium (Join-Path $app 'browser-extension\chromium')
Copy-Item -Recurse -Force dist\extension-firefox (Join-Path $app 'browser-extension\firefox')

$size = (Get-ChildItem $app -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
Write-Output ("Built {0} ({1:N0} MB)" -f $app, $size)
