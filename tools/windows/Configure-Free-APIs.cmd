@echo off
setlocal
cd /d "%~dp0..\.."
title Fieldbook - Free API setup
".venv\Scripts\python.exe" -m fieldbook.accounts.provider_setup
if errorlevel 1 pause
endlocal
