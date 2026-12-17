@echo off
setlocal
cd /d "%~dp0..\.."
start "" "https://github.com/new"
start "" notepad.exe "Demo\02_GIT_GITHUB\GITHUB_SETUP.txt"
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
