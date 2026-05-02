# Stop processes listening on backend (8000) and Vite (3000) dev ports.
$ports = 8000, 3000
foreach ($port in $ports) {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object {
            try {
                Stop-Process -Id $_.OwningProcess -Force -ErrorAction Stop
            } catch {
                # Ignore — port may be owned by another user or already gone
            }
        }
}
