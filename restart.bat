@echo off
setlocal
title The Debater - Restart

set "BASE_DIR=%~dp0"
cd /d "%BASE_DIR%"

echo  Restarting The Debater...
echo  Stopping any server on port 8000...
powershell -NoProfile -ExecutionPolicy Bypass -File "%BASE_DIR%scripts\stop_dev_servers.ps1"
timeout /t 1 /nobreak >nul

rem  Pass through --build to refresh the UI if requested.
call "%BASE_DIR%start.bat" %*
