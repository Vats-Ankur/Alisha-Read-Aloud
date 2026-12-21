# Build the Windows app (dist\Alisha_read_a_loud\Alisha_read_a_loud.exe) with PyInstaller, plus everything the installer ships.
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

$ErrorActionPreference = 'Continue'   # PyInstaller logs to stderr
& $py -m PyInstaller --noconfirm --clean --windowed --name Alisha_read_a_loud `
    --icon (Join-Path $root 'assets\alisha.ico') --distpath dist --workpath build\pyinstaller --specpath build `
    --add-data "$(Join-Path $root 'assets\alisha.ico');assets" --add-data "$(Join-Path $root 'assets\icon64.png');assets" `
    --add-data "$(Join-Path $root 'assets\icon256.png');assets" --add-data "$(Join-Path $root 'assets\icon512.png');assets" `
    --exclude-module pytest --exclude-module tkinter `
    @collect run_alisha.pyw
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
$ErrorActionPreference = 'Stop'

$app = Join-Path $root 'dist\Alisha_read_a_loud'
Copy-Item dist\office-desktop\AlishaOfficeAddin.dll $app -Force
Copy-Item assets\alisha.ico $app -Force
Copy-Item tools\register_windows.ps1 $app -Force
New-Item -ItemType Directory -Force (Join-Path $app 'browser-extension') | Out-Null
Copy-Item dist\alisha-extension-*.zip (Join-Path $app 'browser-extension') -Force
Copy-Item -Recurse -Force dist\extension-chromium (Join-Path $app 'browser-extension\chromium')
Copy-Item -Recurse -Force dist\extension-firefox (Join-Path $app 'browser-extension\firefox')

$size = (Get-ChildItem $app -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
Write-Output ("Built {0} ({1:N0} MB)" -f $app, $size)
