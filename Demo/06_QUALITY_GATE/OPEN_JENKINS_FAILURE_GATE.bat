@echo off
setlocal
cd /d "%~dp0..\.."
start "" "http://127.0.0.1:8080"
start "" notepad.exe "Demo\06_QUALITY_GATE\DEMO.txt"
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
