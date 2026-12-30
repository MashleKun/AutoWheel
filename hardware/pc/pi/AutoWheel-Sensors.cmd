@echo off
setlocal
title AutoWheel - USB sensors - NO DRIVE
echo Raspberry Pi 5 / C1 + HBV camera / Read-only dashboard
echo Clear the rotor and point the camera at a private test area.
echo Keep this window open. Press Ctrl+C here to stop a new session.
echo Use AutoWheel-Stop-Sensors.cmd to stop a reconnected session.
echo http://127.0.0.1:18084/
powershell.exe -NoProfile -NonInteractive -File "%~dp0Sensors.ps1" -Mode USB
if errorlevel 1 pause
