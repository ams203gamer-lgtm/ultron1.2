# Installs the ULTRON system-wide voice modes on the existing Windows companion.
$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$target = "E:\ULTRON-Companion"
$base = "https://raw.githubusercontent.com/ams203gamer-lgtm/ultron1.2/main/companion"
$required = @("server.txt", "token.dpapi")
foreach ($name in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $target $name) -PathType Leaf)) {
        throw "I could not find $target\$name. Keep your existing Windows companion files in that folder and retry."
    }
}

New-Item -ItemType Directory -Force -Path $target | Out-Null
foreach ($name in @("voice_companion.py", "voice_companion.ps1", "voice_requirements.txt")) {
    Write-Host "Downloading $name ..."
    Invoke-WebRequest -Uri "$base/$name" -OutFile (Join-Path $target $name)
}

$packages = Join-Path $target "voice_packages"
$cache = Join-Path $target "pip-cache"
$temp = Join-Path $target "temp"
New-Item -ItemType Directory -Force -Path $packages, $cache, $temp | Out-Null
$env:PIP_CACHE_DIR = $cache
$env:TEMP = $temp
$env:TMP = $temp

Write-Host "Installing voice packages on E: (not C:) ..."
& py -3.12 -m pip install --disable-pip-version-check --no-warn-script-location --target $packages -r (Join-Path $target "voice_requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Voice package installation failed. No startup shortcut was created."
}

$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "ULTRON Voice Companion.lnk"
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$shortcut.Arguments = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $target + '\voice_companion.ps1"'
$shortcut.WorkingDirectory = $target
$shortcut.WindowStyle = 7
$shortcut.Description = "ULTRON Dictation, Voice Edit, and Agent hotkeys"
$shortcut.Save()

Write-Host ""
Write-Host "ULTRON Voice Modes installed."
Write-Host "Ctrl + Space       = start/stop Dictation"
Write-Host "Ctrl + Shift + E   = start/stop Voice Edit (select text first)"
Write-Host "Ctrl + Alt + Space = start/stop Agent Mode"
Write-Host "Voice audio is transcribed locally on this PC. The first use downloads the small Whisper model to E:\ULTRON-Companion\models."
Write-Host "Starting ULTRON Voice Companion ..."
Start-Process -FilePath $shortcut.TargetPath -ArgumentList $shortcut.Arguments -WorkingDirectory $target -WindowStyle Hidden
