@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" -Open
if errorlevel 1 echo Startup failed. Read the error above.
pause
