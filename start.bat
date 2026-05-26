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

set "FRESH=0"
if /I "%~1"=="--fresh" set "FRESH=1"

if "%FRESH%"=="1" (
    echo  Fresh mode: stopping existing dev servers ^(ports 8000, 3000^)...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%BASE_DIR%scripts\stop_dev_servers.ps1"
    timeout /t 2 /nobreak >nul
) else (
    echo  Reuse mode: keep running dev servers if already up.
    echo  Tip: run start.bat --fresh to force restart both backend/frontend.
)

echo.
echo  Checking prerequisites...
echo.

echo  Checking Ollama ^(needed for LLM: topics, script cleaning^)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%BASE_DIR%scripts\ensure_ollama.ps1"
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

echo.
netstat -ano | findstr ":8000" | findstr "LISTENING" >nul
if %errorlevel% neq 0 (
    echo  Starting backend server ^(uvicorn --reload^)...
    start "Debater Backend" cmd /k "cd /d %BASE_DIR%backend && call .venv\Scripts\activate.bat && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
    timeout /t 2 /nobreak >nul
) else (
    echo  Backend already running on port 8000. Reusing existing process.
)

netstat -ano | findstr ":3000" | findstr "LISTENING" >nul
if %errorlevel% neq 0 (
    echo  Starting frontend dev server...
    start "Debater Frontend" cmd /k "cd /d %BASE_DIR%frontend && npm run dev"
    timeout /t 2 /nobreak >nul
) else (
    echo  Frontend already running on port 3000. Reusing existing process.
)

echo.
echo  ============================================
echo   App is available at http://localhost:3000
echo  ============================================
echo.

start "" http://localhost:3000
echo  Press any key to close this launcher.
echo  Running services keep using their existing windows.
pause >nul

