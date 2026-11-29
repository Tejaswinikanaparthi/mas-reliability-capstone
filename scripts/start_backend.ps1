while ($true) {
    Write-Host "[Backend] Starting Uvicorn on 0.0.0.0:8000..."
    python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
    Write-Host "[Backend] Uvicorn stopped. Restarting in 2 seconds..."
    Start-Sleep -Seconds 2
}
