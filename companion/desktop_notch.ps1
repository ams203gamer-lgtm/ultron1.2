# ULTRON always-on desktop notch launcher
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$packages = Join-Path $root "voice_packages"
$serverFile = Join-Path $root "server.txt"
$tokenFile = Join-Path $root "token.dpapi"
$pycache = Join-Path $root "pycache"
$temp = Join-Path $root "temp"

foreach ($required in @($serverFile, $tokenFile)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Required ULTRON connection file is missing: $required"
    }
}

New-Item -ItemType Directory -Force -Path $temp, $pycache | Out-Null
$server = (Get-Content -LiteralPath $serverFile -Raw).Trim().TrimEnd("/")
$encrypted = (Get-Content -LiteralPath $tokenFile -Raw).Trim()
$secure = ConvertTo-SecureString $encrypted
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)

try {
    $env:ULTRON_SERVER = $server
    $env:ULTRON_TOKEN = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    $env:PYTHONPATH = "$packages;$env:PYTHONPATH"
    $env:PYTHONPYCACHEPREFIX = $pycache
    $env:TEMP = $temp
    $env:TMP = $temp
    & py -3.12 (Join-Path $root "desktop_notch.py")
    if ($LASTEXITCODE -ne 0) {
        throw "ULTRON desktop notch exited with code $LASTEXITCODE. Check desktop_notch.log."
    }
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    Remove-Item Env:ULTRON_TOKEN -ErrorAction SilentlyContinue
    Remove-Item Env:ULTRON_SERVER -ErrorAction SilentlyContinue
    Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
}
