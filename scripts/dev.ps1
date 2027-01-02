<#
.SYNOPSIS
    One-command local development launcher for Wodouh (FastAPI :8000 + Next.js :3000).
.EXAMPLE
    .\scripts\dev.ps1
    .\scripts\dev.ps1 -SeparateWindows
#>
param(
    [switch]$SeparateWindows
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$FrontendDir = Join-Path $RepoRoot "frontend"
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment python not found at '$PythonExe'. Create .venv and install requirements first."
    exit 1
}

$NodeDir = Join-Path $env:ProgramFiles "nodejs"
if ((Test-Path $NodeDir) -and ($env:Path -notlike "*$NodeDir*")) {
    $env:Path = "$NodeDir;$env:Path"
}

$NpmCmd = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
if (-not $NpmCmd) {
    Write-Error "npm.cmd not found. Install Node.js or ensure Node.js is on PATH."
    exit 1
}

if ($SeparateWindows) {
    Write-Host "Launching Wodouh Backend (:8000) and Frontend (:3000) in separate windows..." -ForegroundColor Cyan
    Start-Process -FilePath "powershell.exe" -ArgumentList @(
        "-NoExit", "-Command",
        "Set-Location '$RepoRoot'; & '$PythonExe' -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload"
    )
    Start-Process -FilePath "powershell.exe" -ArgumentList @(
        "-NoExit", "-Command",
        "`$env:Path = '$NodeDir;' + `$env:Path; Set-Location '$FrontendDir'; npm.cmd run dev"
    )
    Write-Host "Frontend: http://localhost:3000" -ForegroundColor Green
    Write-Host "Backend:  http://127.0.0.1:8000/docs" -ForegroundColor Green
    exit 0
}

Write-Host "Starting Wodouh FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$BackendProc = Start-Process -FilePath $PythonExe `
    -ArgumentList @("-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload") `
    -WorkingDirectory $RepoRoot `
    -PassThru `
    -NoNewWindow

try {
    $Ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 500
        if ($BackendProc.HasExited) {
            Write-Error "FastAPI backend exited unexpectedly with code $($BackendProc.ExitCode)."
            exit 1
        }
        try {
            $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 2
            if ($resp.status -eq "ok") {
                $Ready = $true
                break
            }
        } catch {
            # still booting
        }
    }

    if ($Ready) {
        Write-Host "Backend healthy -> http://127.0.0.1:8000/docs" -ForegroundColor Green
    } else {
        Write-Warning "Backend is still starting up; launching Next.js frontend anyway..."
    }

    Write-Host "Starting Wodouh Next.js Frontend on http://localhost:3000 (Ctrl+C stops both)..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    try {
        & $NpmCmd.Source run dev
    } finally {
        Pop-Location
    }
} finally {
    if ($BackendProc -and -not $BackendProc.HasExited) {
        Write-Host "`nStopping FastAPI backend (PID $($BackendProc.Id))..." -ForegroundColor Yellow
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
