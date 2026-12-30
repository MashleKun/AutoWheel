@echo off
setlocal
title AutoWheel - Direct Pi Wi-Fi - offline campus demo
echo Connect this PC to AutoWheel-Setup first. No internet is needed.
echo When the server starts, open http://127.0.0.1:18083/
echo Keep this window open. Press Ctrl+C here to stop.
set "ssh=%SystemRoot%\System32\OpenSSH\ssh.exe"
set "testscript=%~dp0Check-AutoWheelDirect.ps1"
powershell.exe -NoProfile -File "%testscript%"
if errorlevel 1 goto fail
start "" powershell.exe -NoProfile -WindowStyle Hidden -File "%testscript%" -WaitForPanel
"%ssh%" -o HostName=192.168.76.1 -o BatchMode=yes -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=8 -o ServerAliveCountMax=3 -o ConnectTimeout=8 -tt -L 127.0.0.1:18083:127.0.0.1:18083 aw-pi "if ss -ltnH 'sport = :18083' | grep -q .; then echo Server-already-running; exec sleep infinity; fi; exec /usr/local/bin/aw-campus"
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check the AutoWheel-Setup connection and keep the Pi powered on.
pause
exit /b 1
