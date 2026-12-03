@echo off
REM Double-click launcher for DocSupportTool. The PowerShell below is embedded
REM in this file; cmd extracts and runs it, then exits before the PS section.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$m='__PS1'+'_BELOW__'; $root='%~dp0'; $t=[IO.File]::ReadAllText('%~f0'); $i=$t.IndexOf($m); iex $t.Substring($i+$m.Length)"
pause
exit /b
__PS1_BELOW__
$ErrorActionPreference = 'Stop'

$venvPython = Join-Path $root '.venv\Scripts\python.exe'
$appPath = Join-Path $root 'src\app.py'

if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host 'ERROR: Virtual environment not found. Run install_or_update.cmd first.' -ForegroundColor Red
    exit 1
}
if (-not (Test-Path -LiteralPath $appPath)) {
    Write-Host 'ERROR: Application not found. Run install_or_update.cmd first.' -ForegroundColor Red
    exit 1
}

$port = 5000
if ($env:DOCSUPPORTTOOL_PORT) { $port = [int]$env:DOCSUPPORTTOOL_PORT }
$url = 'http://127.0.0.1:' + $port
$healthUrl = $url + '/health'

Write-Host ('Starting DocSupportTool on ' + $url + ' ...') -ForegroundColor Cyan

$env:DOCSUPPORTTOOL_PORT = [string]$port
$server = Start-Process -FilePath $venvPython `
    -ArgumentList @($appPath) `
    -WorkingDirectory $root `
    -PassThru `
    -NoNewWindow

$exitCode = 0
try {
    $ready = $false
    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline) {
        if ($server.HasExited) {
            Write-Host ('ERROR: The server exited unexpectedly (code ' + $server.ExitCode + ').') -ForegroundColor Red
            $exitCode = 1
            break
        }
        try {
            $response = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) { $ready = $true; break }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }

    if ($exitCode -eq 0 -and -not $ready) {
        Write-Host 'ERROR: The server did not become ready within 30 seconds.' -ForegroundColor Red
        $exitCode = 1
    }

    if ($exitCode -eq 0) {
        Write-Host 'Server is ready. Opening your browser ...' -ForegroundColor Green
        Start-Process $url | Out-Null
        Write-Host ''
        Write-Host 'DocSupportTool is running. Close this window to stop the server.' -ForegroundColor Yellow
        while (-not $server.HasExited) { Start-Sleep -Seconds 1 }
    }
}
finally {
    if ($server -and -not $server.HasExited) {
        Write-Host 'Stopping DocSupportTool ...' -ForegroundColor Yellow
        Stop-Process -Id $server.Id -Force
    }
}

exit $exitCode