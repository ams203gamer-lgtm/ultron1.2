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

$permissionsFile = Join-Path $root "permissions.json"
$permissions = @{ folders=@(); tools=@() }
if (Test-Path -LiteralPath $permissionsFile) { try { $permissions = Get-Content -LiteralPath $permissionsFile -Raw | ConvertFrom-Json -AsHashtable } catch { $permissions = @{ folders=@(); tools=@() } } }
$toolCandidates = @{
  "visual studio code"=@("$env:LOCALAPPDATA\Programs\Microsoft VS Code\Code.exe","$env:ProgramFiles\Microsoft VS Code\Code.exe")
  "vscode"=@("$env:LOCALAPPDATA\Programs\Microsoft VS Code\Code.exe","$env:ProgramFiles\Microsoft VS Code\Code.exe")
  "notepad++"=@("$env:ProgramFiles\Notepad++\notepad++.exe","${env:ProgramFiles(x86)}\Notepad++\notepad++.exe")
  "pycharm"=@("$env:ProgramFiles\JetBrains\PyCharm*\bin\pycharm64.exe")
  "intellij idea"=@("$env:ProgramFiles\JetBrains\IntelliJ IDEA*\bin\idea64.exe")
  "visual studio"=@("$env:ProgramFiles\Microsoft Visual Studio\*\*\Common7\IDE\devenv.exe")
  "cursor"=@("$env:LOCALAPPDATA\Programs\Cursor\Cursor.exe")
  "windsurf"=@("$env:LOCALAPPDATA\Programs\Windsurf\Windsurf.exe")
}
function Get-InstalledTools {
  $found = [System.Collections.Generic.List[string]]::new()
  foreach ($name in $toolCandidates.Keys) {
    foreach ($pattern in $toolCandidates[$name]) {
      $match = Get-Item -Path $pattern -ErrorAction SilentlyContinue | Select-Object -First 1
      if ($match) { $found.Add($name); break }
    }
  }
  foreach ($pair in @(@("python","python.exe"),@("node","node.exe"),@("java","java.exe"),@("rust","rustc.exe"),@("mysql","mysql.exe"),@("powershell","powershell.exe"))) {
    if (Get-Command $pair[1] -ErrorAction SilentlyContinue) { $found.Add($pair[0]) }
  }
  return @($found | Sort-Object -Unique)
}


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

                if ($command.action -eq "scan_environment") {
                    $installed = Get-InstalledTools
                    $message = (@{installed_tools=$installed;folders=@($permissions.folders);approved_tools=@($permissions.tools)} | ConvertTo-Json -Compress)
                }
                elseif ($command.action -eq "configure_access") {
                    $newFolders = @($command.payload.folders)
                    $newTools = @($command.payload.tools)
                    if ($newFolders.Count -lt 1 -or $newFolders.Count -gt 20) { throw "Select at least one and no more than 20 folders." }
                    foreach ($folder in $newFolders) {
                        $folderText = [string]$folder
                        if (-not [IO.Path]::IsPathRooted($folderText) -or $folderText -match '(^|[\\/])\.\.([\\/]|$)') { throw "Invalid folder permission path." }
                        $resolved = (Resolve-Path -LiteralPath $folderText -ErrorAction Stop).Path
                        if (-not (Test-Path -LiteralPath $resolved -PathType Container)) { throw "Approved path is not a folder." }
                    }
                    $installed = Get-InstalledTools
                    foreach ($tool in $newTools) { if ($installed -notcontains ([string]$tool).ToLowerInvariant()) { throw "Tool is not detected on this PC: $tool" } }
                    $permissions = @{ folders=$newFolders; tools=$newTools }
                    $permissions | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $permissionsFile -Encoding UTF8
                    $message = "Saved $($newFolders.Count) approved folder(s) and $($newTools.Count) approved tool(s) on this Windows PC."
                }
                elseif ($command.action -eq "open_approved_app") {
                    $requested = ([string]$command.payload.app).ToLowerInvariant()
                    if (@($permissions.tools) -notcontains $requested) { throw "This tool has not been approved in ULTRON permissions." }
                    $paths = @($toolCandidates[$requested])
                    $exe = $null
                    foreach ($pattern in $paths) { $candidate = Get-Item -Path $pattern -ErrorAction SilentlyContinue | Select-Object -First 1; if ($candidate) { $exe=$candidate.FullName; break } }
                    if (-not $exe -and $requested -in @("python","node","java","rust","mysql","powershell")) {
                        $cmd = switch ($requested) { "python" {"python.exe"} "node" {"node.exe"} "java" {"java.exe"} "rust" {"rustc.exe"} "mysql" {"mysql.exe"} default {"powershell.exe"} }
                        $exe=(Get-Command $cmd -ErrorAction Stop).Source
                    }
                    if (-not $exe) { throw "Approved tool executable could not be resolved." }
                    Start-Process -FilePath $exe -ErrorAction Stop
                    $message = "Launched approved tool: $requested"
                }
                elseif ($command.action -eq "open_app") {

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
