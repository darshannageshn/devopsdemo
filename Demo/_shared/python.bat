@echo off
rem Called by launchers. Return to the root; do not create a new venv each time.
cd /d "%~dp0..\.."
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv ".venv"
    if errorlevel 1 (
        echo Install Python 3.12 for Windows with the Python launcher, then retry.
        exit /b 1
    )
)
".venv\Scripts\python.exe" -c "import flask,selenium; from importlib.metadata import version; assert version('Flask')=='3.1.1' and version('selenium')=='4.27.1'" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies once into the project virtual environment...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-dev.txt
    if errorlevel 1 exit /b 1
)
exit /b 0
