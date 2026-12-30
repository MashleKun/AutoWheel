@echo off
setlocal
pushd "%~dp0" || exit /b 2
if /i "%~1"=="--check" goto verify
echo AutoWheel ^| Mock chassis ^| Ubuntu-22.04 WSL2
echo When ready, open http://127.0.0.1:18080/ in your browser. Ctrl+C to stop.
wsl.exe -d Ubuntu-22.04 --exec bash scripts/start.sh profile:=demo port:=18080
goto finish
:verify
wsl.exe -d Ubuntu-22.04 --exec bash -c "source /opt/ros/humble/setup.bash && python3 -B tests/unit/test_core.py -v"
:finish
set "aw_rc=%errorlevel%"
popd
if not "%aw_rc%"=="0" if /i not "%~1"=="--check" pause
exit /b %aw_rc%
