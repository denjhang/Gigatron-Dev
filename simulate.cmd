@echo off
setlocal
pushd "%~dp0.local\neutralino-20251201" 2>nul || goto missing
if not exist "resources.neu" goto missing
if not exist "gigatron-128k-win_x64.exe" goto missing
start "" "gigatron-128k-win_x64.exe"
popd
exit /b 0
:missing
echo Original Neutralino package not found. See emulator\README.md.
pause
exit /b 1
