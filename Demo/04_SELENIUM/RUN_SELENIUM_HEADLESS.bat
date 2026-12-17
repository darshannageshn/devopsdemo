@echo off
setlocal
cd /d "%~dp0..\.."
call "%~dp0..\_shared\python.bat"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" Demo\_shared\standalone.py selenium --headless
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
