@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -Command "$listener=Get-NetTCPConnection -LocalPort 8765 -LocalAddress 127.0.0.1 -State Listen -ErrorAction SilentlyContinue; if(!$listener){Write-Host 'No local listener';exit}; $child=Get-CimInstance Win32_Process -Filter ('ProcessId='+$listener.OwningProcess);$parent=Get-CimInstance Win32_Process -Filter ('ProcessId='+$child.ParentProcessId);if($parent.ExecutablePath -eq (Resolve-Path '.\.venv\Scripts\python.exe').Path -and $child.CommandLine -match ' -m fieldbook\.server$' -and $parent.CommandLine -match ' -m fieldbook\.server$'){Stop-Process -Id $child.ProcessId -ErrorAction Stop}else{Write-Error 'Process does not match Fieldbook';exit 1}"
if errorlevel 1 pause
