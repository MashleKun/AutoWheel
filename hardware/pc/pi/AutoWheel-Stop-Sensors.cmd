@echo off
setlocal
title AutoWheel - Stop live test only
powershell.exe -NoProfile -NonInteractive -File "%~dp0Sensors.ps1" -Mode Stop
if errorlevel 1 pause
