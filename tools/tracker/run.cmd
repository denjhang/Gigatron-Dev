@echo off
setlocal
if not defined UCRT64_ROOT set "UCRT64_ROOT=D:\msys64\ucrt64"
set "PATH=%UCRT64_ROOT%\bin;%PATH%"
pushd "%~dp0..\..\build" || exit /b 1
if not exist "tracker\GigatronTracker.exe" (
    echo Build Tracker first. See docs\build-guide.md.
    exit /b 1
)
start "" "tracker\GigatronTracker.exe"
popd
