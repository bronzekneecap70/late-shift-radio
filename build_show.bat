@echo off
cd /d "%~dp0"
title 98.3 The Pine - build the show audio
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"
echo Making all show audio with ElevenLabs (about 7,500 credits the first time) ...
"%PY%" build_voice.py build > build_log.txt 2>&1
type build_log.txt
echo.
echo Done.
pause
