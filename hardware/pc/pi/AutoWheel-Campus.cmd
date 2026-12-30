@echo off
setlocal
title AutoWheel Campus - 10F - Pi 5 - MOCK
echo Keep the window open. Press Ctrl+C to stop.
echo Open http://127.0.0.1:18083/ once the Pi web server is ready.
set "awip="
for /f "delims=" %%I in ('powershell.exe -NoProfile -NonInteractive -File "%~dp0Resolve-AutoWheelPi.ps1"') do set "awip=%%I"
if not defined awip (
    echo Unable to verify the Pi. Check Wi-Fi and try again.
    pause
    exit /b 1
)
echo Verified AutoWheel Pi at %awip%
"%SystemRoot%\System32\OpenSSH\ssh.exe" -o HostName=%awip% -o HostKeyAlias=autowheel.local -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=7 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 -o ExitOnForwardFailure=yes -tt -L 127.0.0.1:18083:127.0.0.1:18083 aw-pi "if ss -ltnH 'sport = :18083' | grep -q .; then echo Server-already-running; exec sleep infinity; fi; exec /usr/local/bin/aw-campus"
set "rc=%errorlevel%"
if not "%rc%"=="0" if not "%rc%"=="130" pause
exit /b %rc%
