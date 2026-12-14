# ULTRON Windows Companion - safe command relay
# Only opens allowlisted apps and public http(s) websites. No shell execution.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$server = (Get-Content (Join-Path $root "server.txt") -Raw).Trim().TrimEnd("/")
$enc = (Get-Content (Join-Path $root "token.dpapi") -Raw).Trim()
$secure = ConvertTo-SecureString $enc
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
$headers = @{"X-ULTRON-TOKEN"=$token}
$log = Join-Path $root "companion.log"
$allowedApps = @("notepad.exe", "calc.exe", "calculator.exe", "explorer.exe")
$lastStatus = [DateTime]::MinValue

function Write-Log([string]$message) {
    Add-Content -LiteralPath $log -Value "$(Get-Date -Format o) $message"
}

while ($true) {
    try {
        if ((Get-Date) - $lastStatus -gt [TimeSpan]::FromSeconds(60)) {
            $status = Invoke-RestMethod -Method Get -Uri "$server/api/status" -Headers $headers -TimeoutSec 30
            Write-Log "CONNECTED status=$($status.status) assistant=$($status.assistant)"
            $lastStatus = Get-Date
        }

        $response = Invoke-RestMethod -Method Get -Uri "$server/api/companion/commands/next" -Headers $headers -TimeoutSec 20
        $command = $response.command

        if ($null -ne $command) {
            $message = ""
            $resultStatus = "completed"
            try {
                if ($command.action -eq "open_app") {
                    $app = [string]$command.payload.app
                    if ($allowedApps -notcontains $app.ToLowerInvariant()) {
                        throw "Application is not permitted by the Windows companion allowlist."
                    }
                    Start-Process -FilePath $app -ErrorAction Stop
                    $message = "Opened $app on Windows."
                }
                elseif ($command.action -eq "open_vscode") {
                    $workspace = [string]$command.payload.workspace
                    $shortcut = [string]$command.payload.shortcut
                    if ($workspace -ne "E:\downloads\test" -or
                        $shortcut -ne "C:\Users\HLCC\OneDrive\Desktop\Visual Studio Code.lnk") {
                        throw "VS Code workspace or shortcut is not authorized."
                    }
                    if (-not (Test-Path -LiteralPath $workspace -PathType Container)) {
                        throw "Authorized workspace folder does not exist."
                    }
                    if (-not (Test-Path -LiteralPath $shortcut -PathType Leaf)) {
                        throw "VS Code desktop shortcut was not found."
                    }
                    Start-Process -FilePath $shortcut -ArgumentList $workspace -ErrorAction Stop
                    $message = "Opened VS Code with E:\downloads\test."
                }
                elseif ($command.action -eq "open_url") {
                    $url = [string]$command.payload.url
                    $uri = [Uri]$url
                    if ($uri.Scheme -notin @("http", "https") -or $uri.IsLoopback -or
                        [string]::IsNullOrWhiteSpace($uri.Host) -or
                        $uri.Host -match '(^localhost$|\.local$)' -or
                        $uri.UserInfo -ne "" -or
                        $uri.Host -notmatch '\.') {
                        throw "Only public http/https website addresses are permitted."
                    }
                    $ip = $null
                    if ([System.Net.IPAddress]::TryParse($uri.Host, [ref]$ip)) {
                        throw "Raw IP addresses are not permitted."
                    }
                    Start-Process -FilePath $uri.AbsoluteUri -ErrorAction Stop
                    $message = "Opened website in the Windows default browser."
                }
                else {
                    throw "Unsupported command type."
                }
            }
            catch {
                $resultStatus = "failed"
                $message = $_.Exception.Message
            }

            $body = @{status=$resultStatus; message=$message} | ConvertTo-Json
            Invoke-RestMethod -Method Post -Uri "$server/api/companion/commands/$($command.id)/result" -Headers $headers -ContentType "application/json" -Body $body -TimeoutSec 20 | Out-Null
            Write-Log "COMMAND $($command.id) $resultStatus $message"
        }
    }
    catch {
        Write-Log "RELAY_ERROR $($_.Exception.Message)"
        Start-Sleep -Seconds 5
    }

    Start-Sleep -Seconds 3
}
