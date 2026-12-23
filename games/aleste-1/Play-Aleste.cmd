@echo off
title Aleste 1 - Gigatron local server
python -I "%~dp0play_web.py" %*
if errorlevel 1 pause
