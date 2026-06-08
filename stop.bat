@echo off
setlocal
title The Debater - Stop

set "BASE_DIR=%~dp0"
cd /d "%BASE_DIR%"

echo  Stopping The Debater server on port 8000...
powershell -NoProfile -ExecutionPolicy Bypass -File "%BASE_DIR%scripts\stop_dev_servers.ps1"
echo  Done. (Ollama is left running in the background.)
echo.
echo  Tip: run stop.bat --ollama to also stop the Ollama server.

if /I "%~1"=="--ollama" (
    echo  Stopping Ollama...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Process ollama -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue"
)

timeout /t 2 /nobreak >nul
