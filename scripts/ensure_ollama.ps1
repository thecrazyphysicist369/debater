# Optional: ensure Ollama is listening for LLM features (topics, script cleaning, etc.).
$url = "http://127.0.0.1:11434/api/tags"
try {
    Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3 | Out-Null
    Write-Host "  Ollama is already running on port 11434."
    exit 0
} catch {
    # not running or not ready
}

Write-Host "  Ollama is not responding on http://127.0.0.1:11434"
if (Get-Command ollama -ErrorAction SilentlyContinue) {
    Write-Host "  Starting ollama serve in a new window..."
    Start-Process cmd.exe -ArgumentList "/k", "ollama serve" -WindowStyle Normal
    Start-Sleep -Seconds 5
    try {
        Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 8 | Out-Null
        Write-Host "  Ollama is up."
    } catch {
        Write-Host "  Ollama may still be loading; keep that window open or use the Ollama system tray app."
    }
} else {
    Write-Host "  Ollama CLI not in PATH. Install from https://ollama.com or start the Ollama desktop app."
    Write-Host '  Note: start.bat does not install Ollama. It only runs ollama serve if the CLI exists on PATH.'
}
exit 0
