while ($true) {
    Write-Host "[Tunnel] Starting Localtunnel on port 8000 with subdomain 'mas-observatory-live'..."
    npx -y localtunnel --port 8000 --subdomain mas-observatory-live
    Write-Host "[Tunnel] Localtunnel exited. Reconnecting in 3 seconds..."
    Start-Sleep -Seconds 3
}
