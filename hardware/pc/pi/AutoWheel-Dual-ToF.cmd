@echo off
setlocal
title AutoWheel - C1 + HBV + dual VL53L1X - NO DRIVE
echo Dual direct I2C wiring only. Keep the lidar rotor clear.
echo Aim the camera at a private test area. Press Ctrl+C to stop.
echo Stop any existing USB-only test before switching profiles.
echo Open http://127.0.0.1:18084/
powershell.exe -NoProfile -NonInteractive -File "%~dp0Sensors.ps1" -Mode Dual
if errorlevel 1 pause
