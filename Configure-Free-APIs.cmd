@echo off
setlocal
cd /d "%~dp0"
title Fieldbook - Free API setup
".venv\Scripts\python.exe" provider_setup.py
if errorlevel 1 pause
endlocal
