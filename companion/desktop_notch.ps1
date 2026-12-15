# ULTRON always-on desktop notch launcher
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$serverFile = Join-Path $root "server.txt"
$tokenFile = Join-Path $root "token.dpapi"
$pythonFile = Join-Path $root "desktop_notch.py"
$packages = Join-Path $root "voice_packages"
$pycache = Join-Path $root "pycache"
$temp = Join-Path $root "temp"
$logFile = Join-Path $root "desktop_notch.log"

try {
    foreach ($required in @($serverFile, $tokenFile, $pythonFile)) {
        if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
            throw "Required ULTRON connection or UI file is missing: $required"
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
        & py -3.12 $pythonFile
        if ($LASTEXITCODE -ne 0) {
            throw "Python exited with code $LASTEXITCODE. See $logFile"
        }
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
        Remove-Item Env:ULTRON_TOKEN -ErrorAction SilentlyContinue
        Remove-Item Env:ULTRON_SERVER -ErrorAction SilentlyContinue
    }
}
catch {
    $nl = [Environment]::NewLine
    $message = "ULTRON Desktop Notch could not start." + $nl + $nl + $_.Exception.Message + $nl + $nl + "Log: " + $logFile
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show($message, "ULTRON startup error", "OK", "Error") | Out-Null
    } catch {
        Write-Error $message
    }
    exit 1
}
