@echo off
title Install PyTorch CUDA 12.8 (Blackwell / newer GPUs)
set "ROOT=%~dp0.."
cd /d "%ROOT%\backend"

if not exist ".venv\Scripts\activate.bat" (
    echo Create the venv first by running start.bat once from the project root.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat
echo.
echo Removing older PyTorch builds ^(avoids mixed cu121/cu128 binaries^)...
pip uninstall -y torch torchvision torchaudio 2>nul

echo.
echo Installing stable torch + torchaudio with cu128 ...
pip install --upgrade torch torchaudio --index-url https://download.pytorch.org/whl/cu128

echo.
pip install --upgrade torchcodec --index-url https://download.pytorch.org/whl/cu128

echo.
echo NOTE: Skip blanket "pip install -r requirements.txt" unless imports break — pip may conflict
echo with styletts2/coqui pins. On Windows, run scripts\setup_ffmpeg_shared.bat if TorchCodec DLL errors.

echo.
echo Verification ^(must print kernel_ok 2.0^):
python -c "import torch; print('torch', torch.__version__); print('cuda:', torch.cuda.is_available()); x=torch.ones(1,device='cuda'); print('kernel_ok', float(x*2)); print('cap:', torch.cuda.get_device_capability(0))"
echo.
pause
