@echo off
setlocal
title AutoWheel - SSH - Pi 5
set "awip="
for /f "delims=" %%I in ('powershell.exe -NoProfile -NonInteractive -File "%~dp0Resolve-AutoWheelPi.ps1"') do set "awip=%%I"
if not defined awip (
    echo Cannot verify the Pi. Check Wi-Fi and SSH.
    pause
    exit /b 1
)
echo Verified AutoWheel Pi at %awip%
set "ssh=%SystemRoot%\System32\OpenSSH\ssh.exe"
if /i "%~1"=="--check" (
    "%ssh%" -T -o HostName=%awip% -o HostKeyAlias=autowheel.local -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=7 aw-pi "hostname; ip -br -4 address show wlan0; systemctl is-active ssh"
    if errorlevel 1 exit /b 1
    exit /b 0
)
"%ssh%" -o HostName=%awip% -o HostKeyAlias=autowheel.local -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=7 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 aw-pi
set "rc=%errorlevel%"
if not "%rc%"=="0" pause
exit /b %rc%
