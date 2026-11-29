# scripts/start_public_online.ps1
# Starts both the FastAPI backend and the Cloudflare public HTTPS tunnel.

$RootDir = Resolve-Path "$PSScriptRoot\.."

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Starting MAS Reliability Observatory Online for Everyone" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Start FastAPI Backend if not already running
$backendConn = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if (-not $backendConn) {
    Write-Host "[1/2] Starting Uvicorn backend on port 8000..." -ForegroundColor Yellow
    Start-Process -FilePath "python" -ArgumentList "-m uvicorn api.main:app --host 0.0.0.0 --port 8000" -WorkingDirectory $RootDir -WindowStyle Minimized
    Start-Sleep -Seconds 3
} else {
    Write-Host "[1/2] Backend is already running on port 8000." -ForegroundColor Green
}

# Cloudflare Tunnel must be installed from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
# 2. Start Cloudflare Tunnel
Write-Host "[2/2] Launching Cloudflare Tunnel for global public access..." -ForegroundColor Yellow
& cloudflared tunnel --url http://127.0.0.1:8000
