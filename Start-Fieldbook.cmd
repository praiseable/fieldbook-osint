@echo off
setlocal
cd /d "%~dp0"
set "FIELDBOOK_OPEN=desk"
if /i "%~1"=="monitor" set "FIELDBOOK_OPEN=monitor"
if /i "%~1"=="library" set "FIELDBOOK_OPEN=library"
if /i "%~1"=="tools" set "FIELDBOOK_OPEN=tools"
".venv\Scripts\python.exe" -m fieldbook.access 8765 %FIELDBOOK_OPEN% 2>nul
if not errorlevel 1 exit /b 0
".venv\Scripts\python.exe" -m fieldbook.server
if errorlevel 1 pause
