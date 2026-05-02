@echo off
title Install FFmpeg Shared (for TorchCodec / Coqui TTS on Windows)
echo.
echo TorchCodec needs FFmpeg *shared* DLLs ^(avcodec, etc.^). This installs:
echo   winget install -e --id Gyan.FFmpeg.Shared
echo.
echo After install, restart your terminal and run start.bat again so PATH is picked up.
echo.
pause
winget install -e --id Gyan.FFmpeg.Shared --accept-package-agreements --accept-source-agreements
echo.
echo Done. Open a NEW cmd window and run start.bat from the project root.
pause
