@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" access.py 8765 tools 2>nul
if not errorlevel 1 exit /b 0
set FIELDBOOK_OPEN=tools
".venv\Scripts\python.exe" server.py
if errorlevel 1 pause
