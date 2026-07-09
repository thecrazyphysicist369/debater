@echo off
setlocal
title The Debater

echo.
echo  ============================================
echo       The Debater - Chat to Voice
echo  ============================================
echo.

set "BASE_DIR=%~dp0"
cd /d "%BASE_DIR%"

rem  Flags:
rem    --build   force a fresh frontend build (use after changing UI code)
rem    --fresh   stop any backend already running on port 8000 first
set "FORCE_BUILD=0"
set "FRESH=0"
:parse_args
if /I "%~1"=="--build" set "FORCE_BUILD=1"
if /I "%~1"=="--fresh" set "FRESH=1"
if not "%~1"=="" ( shift & goto parse_args )

if "%FRESH%"=="1" (
    echo  Fresh mode: stopping any server on port 8000...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%BASE_DIR%scripts\stop_dev_servers.ps1"
    timeout /t 1 /nobreak >nul
)

echo  Checking prerequisites...
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo  ERROR: Python not found. Install Python 3.10+ and add to PATH.
    pause
    exit /b 1
)

where node >nul 2>nul
if %errorlevel% neq 0 (
    echo  ERROR: Node.js not found. Install Node 18+ and add to PATH.
    pause
    exit /b 1
)

echo  Ensuring Ollama is running (hidden, for LLM features)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%BASE_DIR%scripts\ensure_ollama.ps1"
echo.

if not exist "backend\.venv" (
    echo  Backend virtual environment not found. Creating...
    cd /d "%BASE_DIR%backend"
    python -m venv .venv
    call .venv\Scripts\activate.bat
    echo  Installing PyTorch with CUDA ^(cu128 - RTX 40/50 series^)...
    pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
    echo  Installing Python dependencies...
    pip install -r requirements.txt
    cd /d "%BASE_DIR%"
)

if not exist "frontend\node_modules" (
    echo  Frontend dependencies not found. Installing...
    cd /d "%BASE_DIR%frontend"
    call npm install
    cd /d "%BASE_DIR%"
)

rem  Build the React app so FastAPI can serve it (no separate Vite window).
set "NEED_FRONTEND_BUILD=0"
if "%FORCE_BUILD%"=="1" (
    set "NEED_FRONTEND_BUILD=1"
) else if not exist "frontend\dist\index.html" (
    set "NEED_FRONTEND_BUILD=1"
) else (
    rem Rebuild when any frontend source file is newer than the last dist build.
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
      "$dist = Join-Path '%BASE_DIR%' 'frontend\dist\index.html';" ^
      "$srcNewest = (Get-ChildItem (Join-Path '%BASE_DIR%' 'frontend\src') -Recurse -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1).LastWriteTime;" ^
      "if ($srcNewest -gt (Get-Item $dist).LastWriteTime) { exit 1 } else { exit 0 }" >nul 2>nul
    if errorlevel 1 set "NEED_FRONTEND_BUILD=1"
)

if "%NEED_FRONTEND_BUILD%"=="1" (
    echo  Building frontend...
    cd /d "%BASE_DIR%frontend"
    call npm run build
    if errorlevel 1 (
        echo  ERROR: Frontend build failed.
        cd /d "%BASE_DIR%"
        pause
        exit /b 1
    )
    cd /d "%BASE_DIR%"
) else (
    echo  Using up-to-date frontend build ^(run start.bat --build to force refresh^).
)

echo.
netstat -ano | findstr ":8000" | findstr "LISTENING" >nul
if %errorlevel% equ 0 (
    echo  A server is already running on port 8000.
    echo  Run "restart.bat" or "start.bat --fresh" to restart it.
    echo.
    start "" http://localhost:8000
    echo  Opened http://localhost:8000
    pause
    exit /b 0
)

rem  Open the browser shortly after the server starts (hidden helper, no window).
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Job { Start-Sleep -Seconds 4; Start-Process 'http://localhost:8000' } | Out-Null" >nul 2>nul

echo  ============================================
echo   The Debater is starting at http://localhost:8000
echo   This window IS the app. Press Ctrl+C to stop it.
echo   To restart later, just run start.bat again.
echo  ============================================
echo.

cd /d "%BASE_DIR%backend"
call .venv\Scripts\activate.bat
uvicorn app.main:app --host 0.0.0.0 --port 8000

echo.
echo  The Debater has stopped.
pause
