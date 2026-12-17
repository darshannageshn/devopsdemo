@echo off
setlocal
cd /d "%~dp0..\.."
py -3.12 "Demo\_shared\standalone.py" git
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Git or Python 3.12 is unavailable, or the Git demonstration failed.
pause
exit /b 1
