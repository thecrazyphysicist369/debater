@echo off
title Install PyTorch NIGHTLY CUDA 12.8 (Blackwell / RTX 50 when stable fails)
set "ROOT=%~dp0.."
cd /d "%ROOT%\backend"

if not exist ".venv\Scripts\activate.bat" (
    echo Create the venv first by running start.bat once from the project root.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat
echo.
echo Removing previous PyTorch packages...
pip uninstall -y torch torchvision torchaudio 2>nul

echo.
echo Installing NIGHTLY torch + torchaudio from cu128 ^(includes newer GPU arch kernels sooner^)...
pip install --pre --upgrade torch torchaudio --index-url https://download.pytorch.org/whl/nightly/cu128

pip install --upgrade torchcodec --index-url https://download.pytorch.org/whl/nightly/cu128

echo.
echo NOTE: On Windows install FFmpeg Shared: winget install -e --id Gyan.FFmpeg.Shared
echo ^(or run scripts\setup_ffmpeg_shared.bat^)

echo.
echo NOTE: Avoid blanket "pip install -r requirements.txt" if resolver conflicts appear.

echo.
echo Verification ^(expect cuda True and kernel_ok 2.0^):
python -c "import torch; print('torch', torch.__version__); print('cuda:', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else ''); x=torch.ones(1,device='cuda'); print('kernel_ok', float(x*2)); print('cap:', torch.cuda.get_device_capability(0) if torch.cuda.is_available() else None)"

echo.
pause
