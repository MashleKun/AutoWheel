@echo off
setlocal
title AutoWheel Pi 5 - ROS 2 Humble - MOCK ONLY
echo AutoWheel - Raspberry Pi 5 - simulated sensors and wheels
echo After the web server starts, open http://127.0.0.1:18082/ on this PC.
echo Keep this window open. Press Ctrl+C here to stop the demo.
"%SystemRoot%\System32\OpenSSH\ssh.exe" -o BatchMode=yes -o ExitOnForwardFailure=yes -tt -L 127.0.0.1:18082:127.0.0.1:8080 aw-pi "if ss -ltnH 'sport = :8080' | grep -q .; then echo Port-8080-busy-on-Pi; exit 3; fi; exec aw demo"
set "awrc=%errorlevel%"
if not "%awrc%"=="0" if not "%awrc%"=="130" pause
exit /b %awrc%
