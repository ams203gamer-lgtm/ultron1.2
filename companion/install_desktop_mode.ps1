# Install ULTRON's always-on desktop notch and cursor scan support.
$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$target = "E:\ULTRON-Companion"
$base = "https://raw.githubusercontent.com/ams203gamer-lgtm/ultron1.2/main/companion"
foreach ($name in @("server.txt", "token.dpapi")) {
    if (-not (Test-Path -LiteralPath (Join-Path $target $name) -PathType Leaf)) {
        throw "Missing $target\$name. Keep your existing Windows companion credentials in place."
    }
}
New-Item -ItemType Directory -Force -Path $target | Out-Null
foreach ($name in @("voice_companion.py", "voice_companion.ps1", "voice_requirements.txt", "desktop_notch.py", "desktop_notch.ps1", "ultron_scan.py")) {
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
Write-Host "Installing / updating ULTRON voice and UI automation packages on E: ..."
& py -3.12 -m pip install --disable-pip-version-check --no-warn-script-location --target $packages --upgrade -r (Join-Path $target "voice_requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Package installation failed. No new startup shortcut was created." }

$startup = [Environment]::GetFolderPath("Startup")
$shell = New-Object -ComObject WScript.Shell
$voiceShortcutPath = Join-Path $startup "ULTRON Voice Companion.lnk"
$voiceShortcut = $shell.CreateShortcut($voiceShortcutPath)
$voiceShortcut.TargetPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$voiceShortcut.Arguments = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $target + '\voice_companion.ps1"'
$voiceShortcut.WorkingDirectory = $target
$voiceShortcut.WindowStyle = 7
$voiceShortcut.Description = "ULTRON voice modes"
$voiceShortcut.Save()

$notchShortcutPath = Join-Path $startup "ULTRON Desktop Notch.lnk"
$notchShortcut = $shell.CreateShortcut($notchShortcutPath)
$notchShortcut.TargetPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$notchShortcut.Arguments = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $target + '\desktop_notch.ps1"'
$notchShortcut.WorkingDirectory = $target
$notchShortcut.WindowStyle = 7
$notchShortcut.Description = "ULTRON always-on desktop notch"
$notchShortcut.Save()

Write-Host "Stopping any older ULTRON desktop notch instance ..."
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*desktop_notch.py*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 700
Write-Host "Starting ULTRON desktop notch ..."
$notchProcess = Start-Process -FilePath $notchShortcut.TargetPath -ArgumentList $notchShortcut.Arguments -WorkingDirectory $target -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 3
$notchProcess.Refresh()
if ($notchProcess.HasExited) {
    $log = Join-Path $target "desktop_notch.log"
    if (Test-Path $log) { Get-Content $log -Tail 35 }
    throw "The ULTRON notch exited during startup. See $log for details."
}
Write-Host "ULTRON notch process is running. A small red U button stays at the top-right to hide/show the notch."
Write-Host "Starting ULTRON voice companion ..."
Start-Process -FilePath $voiceShortcut.TargetPath -ArgumentList $voiceShortcut.Arguments -WorkingDirectory $target -WindowStyle Hidden
Write-Host "Installed. The notch will start with Windows. Use the red U button on-screen to show or hide it."
