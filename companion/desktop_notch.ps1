# ULTRON always-on desktop notch launcher
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$packages = Join-Path $root "voice_packages"
$pycache = Join-Path $root "pycache"
$temp = Join-Path $root "temp"
New-Item -ItemType Directory -Force -Path $temp, $pycache | Out-Null
$env:PYTHONPATH = "$packages;$env:PYTHONPATH"
$env:PYTHONPYCACHEPREFIX = $pycache
$env:TEMP = $temp
$env:TMP = $temp
try {
    & py -3.12 (Join-Path $root "desktop_notch.py")
    if ($LASTEXITCODE -ne 0) { throw "ULTRON desktop notch exited with code $LASTEXITCODE." }
}
finally {
    Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
}
