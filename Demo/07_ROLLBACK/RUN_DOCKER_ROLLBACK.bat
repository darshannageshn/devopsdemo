@echo off
setlocal
cd /d "%~dp0..\.."
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "Demo\_shared\docker_demo.ps1" -Action rollback
if errorlevel 1 goto failed
echo.
echo Completed.
pause
exit /b 0
:failed
echo.
echo Demo failed or prerequisites are missing. Read the message above.
pause
exit /b 1
