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
if (Test-Path -LiteralPath $permissionsFile) { try { $permissions = Get-Content -LiteralPath $permissionsFile -Raw | ConvertFrom-Json } catch { $permissions = @{ folders=@(); tools=@() } } }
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
  foreach ($pair in @(@("python","python.exe"),@("node","node.exe"),@("java","java.exe"),@("rust","rustc.exe"),@("mysql","mysql.exe"))) {
    if (Get-Command $pair[1] -ErrorAction SilentlyContinue) { $found.Add($pair[0]) }
  }
  return @($found | Sort-Object -Unique)
}


function Write-Log([string]$message) {
    Add-Content -LiteralPath $log -Value "$(Get-Date -Format o) $message"
}

function Get-ScopedPath([string]$candidate, [bool]$mustExist) {
    if ([string]::IsNullOrWhiteSpace($candidate) -or $candidate -match '(^|[\\/])\.{1,2}[ .]*([\\/]|$)' -or $candidate -match '^[A-Za-z]:\\[^:]*:') { throw "Invalid local path." }
    $full = [IO.Path]::GetFullPath($candidate)
    $matchedRoot = $null
    foreach ($rootPath in @($permissions.folders)) {
        $rootFull = [IO.Path]::GetFullPath([string]$rootPath).TrimEnd('\')
        if ($full.Equals($rootFull, [StringComparison]::OrdinalIgnoreCase) -or $full.StartsWith($rootFull + '\', [StringComparison]::OrdinalIgnoreCase)) { $matchedRoot = $rootFull; break }
    }
    if (-not $matchedRoot) { throw "This path is outside ULTRON's approved folders." }
    $finalEntry = Get-Item -LiteralPath $full -Force -ErrorAction SilentlyContinue
    if ($finalEntry -and (($finalEntry.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) { throw "Symbolic links and reparse points are not permitted in approved file paths." }
    $probe = $full
    if (-not $mustExist -and -not (Test-Path -LiteralPath $probe)) {
        $probe = Split-Path -Parent $full
        if (-not (Test-Path -LiteralPath $probe -PathType Container)) { throw "The destination folder does not exist." }
    }
    if ($mustExist -and -not (Test-Path -LiteralPath $probe -PathType Leaf)) { throw "The requested file does not exist." }
    $resolvedProbe = (Resolve-Path -LiteralPath $probe -ErrorAction Stop).Path
    if (-not ($resolvedProbe.Equals($matchedRoot, [StringComparison]::OrdinalIgnoreCase) -or $resolvedProbe.StartsWith($matchedRoot + '\', [StringComparison]::OrdinalIgnoreCase))) { throw "Resolved path escaped the approved folder." }
    $walk = $resolvedProbe
    while ($walk -and ($walk.Equals($matchedRoot, [StringComparison]::OrdinalIgnoreCase) -or $walk.StartsWith($matchedRoot + '\', [StringComparison]::OrdinalIgnoreCase))) {
        $item = Get-Item -LiteralPath $walk -Force -ErrorAction Stop
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw "Symbolic links and reparse points are not permitted in approved file paths." }
        if ($walk.Equals($matchedRoot, [StringComparison]::OrdinalIgnoreCase)) { break }
        $walk = Split-Path -Parent $walk
    }
    return $full
}
function Confirm-LocalAction([string]$title, [string]$details) {
    Add-Type -AssemblyName System.Windows.Forms
    $answer = [System.Windows.Forms.MessageBox]::Show("$details`r`n`r`nAllow this one action?", $title,
        [System.Windows.Forms.MessageBoxButtons]::YesNo, [System.Windows.Forms.MessageBoxIcon]::Warning,
        [System.Windows.Forms.MessageBoxDefaultButton]::Button2)
    return $answer -eq [System.Windows.Forms.DialogResult]::Yes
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
                    $message = (@{installed_tools=@($installed);folders=@($permissions.folders);approved_tools=@($permissions.tools)} | ConvertTo-Json -Compress)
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
                        $canonicalRoot = [IO.Path]::GetFullPath($resolved)
                        if ($canonicalRoot.TrimEnd('\\') -eq [IO.Path]::GetPathRoot($canonicalRoot).TrimEnd('\\')) { throw "Choose a specific folder, not an entire drive." }
                    }
                    $installed = Get-InstalledTools
                    foreach ($tool in $newTools) { if ($installed -notcontains ([string]$tool).ToLowerInvariant()) { throw "Tool is not detected on this PC: $tool" } }
                    $permissions = @{ folders=$newFolders; tools=$newTools }
                    $permissions | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $permissionsFile -Encoding UTF8
                    $message = "Saved $($newFolders.Count) approved folder(s) and $($newTools.Count) approved tool(s) on this Windows PC."
                }

                elseif ($command.action -eq "read_approved_file") {
                    $path = Get-ScopedPath ([string]$command.payload.path) $true
                    $info = Get-Item -LiteralPath $path -Force
                    if ($info.Length -gt 262144) { throw "Files larger than 256 KB cannot be read through this endpoint." }
                    $message = [IO.File]::ReadAllText($path)
                }
                elseif ($command.action -eq "write_approved_file") {
                    $path = Get-ScopedPath ([string]$command.payload.path) $false
                    $existing = Test-Path -LiteralPath $path -PathType Leaf
                    if (Test-Path -LiteralPath $path -PathType Container) { throw "A folder cannot be overwritten as a file." }
                    if ($existing -and (Get-Item -LiteralPath $path -Force).Length -gt 1048576) { throw "Files larger than 1 MB cannot be overwritten through this endpoint." }
                    $verb = if ($existing) { "overwrite" } else { "create" }
                    $preview = [string]$command.payload.content
                    if ($preview.Length -gt 700) { $preview = $preview.Substring(0,700) + "`r`n[preview truncated]" }
                    $choice = Confirm-LocalAction "ULTRON file edit approval" "ULTRON wants to $verb this file:`r`n$path`r`n`r`nCONTENT PREVIEW:`r`n$preview"
                    if (-not $choice) { throw "You declined this file edit on Windows." }
                    $utf8 = New-Object System.Text.UTF8Encoding($false)
                    [IO.File]::WriteAllText($path, [string]$command.payload.content, $utf8)
                    $message = "Saved file after Windows confirmation: $path"
                }
                elseif ($command.action -eq "run_approved_code") {
                    $path = Get-ScopedPath ([string]$command.payload.path) $true
                    $language = ([string]$command.payload.language).ToLowerInvariant()
                    $extension = [IO.Path]::GetExtension($path).ToLowerInvariant()
                    $map = @{ python=@(".py","python","python.exe"); javascript=@(".js","node","node.exe"); java=@(".java","java","java.exe");  }
                    if (-not $map.ContainsKey($language) -or $extension -ne $map[$language][0]) { throw "File extension does not match the requested language." }
                    if (@($permissions.tools) -notcontains $map[$language][1]) { throw "Approve the $language tool in PC Access Setup first." }
                    if ((Get-Item -LiteralPath $path -Force).Length -gt 524288) { throw "Code files larger than 512 KB cannot be run through this endpoint." }
                    $exe = (Get-Command $map[$language][2] -ErrorAction Stop).Source
                    $codePreview = [IO.File]::ReadAllText($path)
                    if ($codePreview.Length -gt 700) { $codePreview = $codePreview.Substring(0,700) + "`r`n[preview truncated]" }
                    $choice = Confirm-LocalAction "ULTRON code execution approval" "ULTRON wants to run this $language file:`r`n$path`r`n`r`nCode runs with your Windows account permissions and may access other files or the network. Review it first.`r`n`r`nCODE PREVIEW:`r`n$codePreview"
                    if (-not $choice) { throw "You declined code execution on Windows." }
                    $psi = New-Object System.Diagnostics.ProcessStartInfo
                    $psi.FileName = $exe; $psi.Arguments = '"' + $path + '"'
                    $psi.WorkingDirectory = Split-Path -Parent $path
                    $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
                    $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true
                    $proc = New-Object System.Diagnostics.Process; $proc.StartInfo = $psi
                    [void]$proc.Start()
                    $stdoutTask = $proc.StandardOutput.ReadToEndAsync()
                    $stderrTask = $proc.StandardError.ReadToEndAsync()
                    if (-not $proc.WaitForExit(15000)) { $proc.Kill(); throw "Code execution timed out after 15 seconds." }
                    $stdout = $stdoutTask.Result; $stderr = $stderrTask.Result
                    $message = "Exit code: $($proc.ExitCode)`r`nOUTPUT:`r`n$stdout`r`nERROR:`r`n$stderr"
                    if ($message.Length -gt 900) { $message = $message.Substring(0,900) }
                }
                elseif ($command.action -eq "open_approved_app") {
                    $requested = ([string]$command.payload.app).ToLowerInvariant()
                    if (@($permissions.tools) -notcontains $requested) { throw "This tool has not been approved in ULTRON permissions." }
                    $paths = @($toolCandidates[$requested])
                    $exe = $null
                    foreach ($pattern in $paths) { $candidate = Get-Item -Path $pattern -ErrorAction SilentlyContinue | Select-Object -First 1; if ($candidate) { $exe=$candidate.FullName; break } }
                    if (-not $exe -and $requested -in @("python","node","java","rust","mysql")) {
                        $cmd = switch ($requested) { "python" {"python.exe"} "node" {"node.exe"} "java" {"java.exe"} "rust" {"rustc.exe"} "mysql" {"mysql.exe"} default { throw "Unsupported tool." } }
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
            Write-Log "COMMAND $($command.id) $resultStatus action=$($command.action)"
        }
    }
    catch {
        Write-Log "RELAY_ERROR $($_.Exception.Message)"
        Start-Sleep -Seconds 5
    }

    Start-Sleep -Seconds 3
}
