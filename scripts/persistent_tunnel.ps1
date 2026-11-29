$keyPath = "$HOME\.ssh\id_ed25519"
while ($true) {
    Write-Host "[Tunnel] Connecting port 8000 to serveo.net..."
    & "C:\Windows\System32\OpenSSH\ssh.exe" -i $keyPath -o StrictHostKeyChecking=no -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -R 80:127.0.0.1:8000 serveo.net
    Write-Host "[Tunnel] Disconnected. Reconnecting in 3 seconds..."
    Start-Sleep -Seconds 3
}
