@echo off
cd /d "%~dp0"
title 98.3 The Pine - setup and voice samples
echo === 98.3 The Pine: setup and voice samples ===
echo.
where winget >nul 2>nul || (echo winget is not on this PC. & pause & exit /b 1)

set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" (
  echo Installing Python 3.12 ...
  winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
)
if not exist "%PY%" (echo Python was not found at %PY% & pause & exit /b 1)

set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"
where ffmpeg >nul 2>nul || (
  echo Installing ffmpeg ...
  winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
)
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"
where ffmpeg >nul 2>nul || (echo ffmpeg was not found after install. & pause & exit /b 1)

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo.
  echo *** Notepad opens now. Replace paste_your_key_here with your ElevenLabs API key.
  echo *** Then save and close Notepad to continue.
  start /wait notepad ".env"
)
findstr /c:"paste_your_key_here" ".env" >nul && (echo The key is not in .env yet. Open .env, add the key, and run this file again. & pause & exit /b 1)

echo.
echo Checking voices and making samples ...
"%PY%" build_voice.py voices > setup_log.txt 2>&1
"%PY%" build_voice.py samples >> setup_log.txt 2>&1
type setup_log.txt
echo.
echo Done. Open the samples folder to listen.
pause
