@echo off
setlocal
cd /d "%~dp0..\.."
set "RESULTS=Demo\04_SELENIUM\Saved_Runs"
if not exist "%RESULTS%\LATEST_PASS.txt" (
    echo No saved result yet. Run the corresponding live demo once.
    pause
    exit /b 1
)
set "RUN="
set /p RUN=<"%RESULTS%\LATEST_PASS.txt"
if not defined RUN goto missing
if not exist "%RESULTS%\%RUN%\results.html" goto missing
start "" "%RESULTS%\%RUN%\results.html"
exit /b 0
:missing
echo Saved HTML result not found. Run the live demo again.
pause
exit /b 1
