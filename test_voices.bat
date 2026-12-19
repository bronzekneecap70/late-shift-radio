@echo off
cd /d "%~dp0"
title 98.3 The Pine - test the new voice rhythm
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"
echo Making 4 test parts with the new one-take dialogue (about 1,900 credits) ...
"%PY%" build_voice.py test open after_chattahoochee request_teresa call_linda > test_log.txt 2>&1
type test_log.txt
echo.
echo Done. Listen to the test_ files in the samples folder.
pause
