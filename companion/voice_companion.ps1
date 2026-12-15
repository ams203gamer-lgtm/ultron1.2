# ULTRON Voice Companion launcher
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$serverFile = Join-Path $root "server.txt"
$tokenFile = Join-Path $root "token.dpapi"
$pythonFile = Join-Path $root "voice_companion.py"
$packages = Join-Path $root "voice_packages"
$temp = Join-Path $root "temp"
$pycache = Join-Path $root "pycache"

foreach ($required in @($serverFile, $tokenFile, $pythonFile)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Required ULTRON voice file is missing: $required"
    }
}

New-Item -ItemType Directory -Force -Path $temp, $pycache | Out-Null
$server = (Get-Content -LiteralPath $serverFile -Raw).Trim().TrimEnd("/")
$encrypted = (Get-Content -LiteralPath $tokenFile -Raw).Trim()
$secure = ConvertTo-SecureString $encrypted
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $env:ULTRON_SERVER = $server
    $env:ULTRON_LOCAL_STT_MODEL = "small"
    $env:ULTRON_TOKEN = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    $env:PYTHONPATH = "$packages;$env:PYTHONPATH"
    $env:PYTHONPYCACHEPREFIX = $pycache
    $env:TEMP = $temp
    $env:TMP = $temp
    & py -3.12 $pythonFile
    if ($LASTEXITCODE -ne 0) {
        throw "ULTRON Voice Companion exited with code $LASTEXITCODE."
    }
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    Remove-Item Env:ULTRON_TOKEN -ErrorAction SilentlyContinue
    Remove-Item Env:ULTRON_SERVER -ErrorAction SilentlyContinue
}
