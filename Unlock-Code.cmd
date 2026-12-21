@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" access.py 8765 --code
if errorlevel 1 echo Start Fieldbook before requesting a code.
pause
