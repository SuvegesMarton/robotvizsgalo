@echo off
REM Master setup + GitHub updater for DocSupportTool (Windows).
REM The PowerShell below is embedded in this file; cmd extracts and runs it.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$m='__PS1'+'_BELOW__'; $root='%~dp0'; $t=[IO.File]::ReadAllText('%~f0'); $i=$t.IndexOf($m); iex $t.Substring($i+$m.Length)"
pause
exit /b
__PS1_BELOW__
$ErrorActionPreference = 'Stop'

$repoUrl  = 'https://github.com/SuvegesMarton/robotvizsgalo.git'
$branch   = 'main'
$src      = Join-Path $root 'src'
$venv     = Join-Path $root '.venv'
$venvPy   = Join-Path $venv 'Scripts\python.exe'
$envFile  = Join-Path $root '.env'
$runCmd   = Join-Path $root 'run.cmd'

function Test-Command($name) {
    return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}

function Install-Winget($id) {
    Write-Host ('Installing ' + $id + ' via winget ...') -ForegroundColor Cyan
    winget install -e --id $id --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) {
        Write-Host ('ERROR: Failed to install ' + $id + ' (winget code ' + $LASTEXITCODE + ').') -ForegroundColor Red
        exit 1
    }
}

# 1. Prerequisites -----------------------------------------------------------
if (-not (Test-Command 'python')) { Install-Winget 'Python.Python.3.12' }
if (-not (Test-Command 'git'))    { Install-Winget 'Git.Git' }

# Refresh PATH so freshly installed tools are visible in this session.
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')

# 2. GitHub: clone on first run, otherwise hard-reset to the remote branch --
if (-not (Test-Path -LiteralPath $src)) {
    Write-Host 'Cloning repository into src\ ...' -ForegroundColor Cyan
    git clone --branch $branch $repoUrl $src
    if ($LASTEXITCODE -ne 0) { Write-Host 'ERROR: git clone failed.' -ForegroundColor Red; exit 1 }
} else {
    Write-Host 'Updating src\ to the latest commit ...' -ForegroundColor Cyan
    git -C $src fetch origin
    if ($LASTEXITCODE -ne 0) { Write-Host 'ERROR: git fetch failed.' -ForegroundColor Red; exit 1 }
    git -C $src reset --hard ('origin/' + $branch)
    if ($LASTEXITCODE -ne 0) { Write-Host 'ERROR: git reset failed.' -ForegroundColor Red; exit 1 }
}

# 3. Virtual environment + dependencies -------------------------------------
if (-not (Test-Path -LiteralPath $venvPy)) {
    Write-Host 'Creating virtual environment in .venv\ ...' -ForegroundColor Cyan
    python -m venv $venv
    if ($LASTEXITCODE -ne 0) { Write-Host 'ERROR: venv creation failed.' -ForegroundColor Red; exit 1 }
}

Write-Host 'Upgrading pip and installing dependencies ...' -ForegroundColor Cyan
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -r (Join-Path $src 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Write-Host 'ERROR: dependency installation failed.' -ForegroundColor Red; exit 1 }

# 4. Secrets: prompt once for the Gemini API key ----------------------------
if (-not (Test-Path -LiteralPath $envFile)) {
    Write-Host ''
    Write-Host 'A Gemini API key is required. Get one at https://aistudio.google.com/apikey' -ForegroundColor Yellow
    $key = Read-Host 'Paste your Gemini API key'
    if ([string]::IsNullOrWhiteSpace($key)) {
        Write-Host 'ERROR: No API key provided. Cannot continue.' -ForegroundColor Red
        exit 1
    }
    Set-Content -LiteralPath $envFile -Value ('GEMINI_API_KEY=' + $key.Trim()) -Encoding UTF8
    Write-Host 'Saved .env' -ForegroundColor Green
} else {
    Write-Host '.env already exists; leaving it untouched.' -ForegroundColor DarkGray
}

# 5. Desktop shortcut to run.cmd --------------------------------------------
try {
    $desktop = [Environment]::GetFolderPath('Desktop')
    $lnkPath = Join-Path $desktop 'DocSupportTool.lnk'
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($lnkPath)
    $shortcut.TargetPath = $runCmd
    $shortcut.WorkingDirectory = $root
    $shortcut.WindowStyle = 1
    $shortcut.Description = 'Launch DocSupportTool'
    $shortcut.Save()
    Write-Host ('Created desktop shortcut: ' + $lnkPath) -ForegroundColor Green
} catch {
    Write-Host ('WARNING: Could not create desktop shortcut: ' + $_.Exception.Message) -ForegroundColor Yellow
}

Write-Host ''
Write-Host 'Setup complete. Double-click run.cmd (or the desktop shortcut) to launch.' -ForegroundColor Green