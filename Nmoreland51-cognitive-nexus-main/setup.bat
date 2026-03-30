@echo off
REM Cognitive Nexus AI - Setup script
setlocal

set "PYTHON_CMD="
set "PIP_CMD="
python --version >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=python"
    set "PIP_CMD=python -m pip"
)

if not defined PYTHON_CMD (
    py --version >nul 2>&1
    if not errorlevel 1 (
        set "PYTHON_CMD=py"
        set "PIP_CMD=py -m pip"
    )
)

echo.
echo ========================================
echo   Cognitive Nexus AI - Setup
echo ========================================
echo.

if not defined PYTHON_CMD (
    echo Python was not found in this terminal.
    echo Install Python 3 from https://www.python.org/downloads/windows/
    echo Make sure python.exe is added to PATH during setup.
    pause
    exit /b 1
)

echo Python detected.
%PYTHON_CMD% --version
echo.

echo Installing dependencies...
%PIP_CMD% install -r requirements.txt

if errorlevel 1 (
    echo Failed to install dependencies.
    pause
    exit /b 1
)

echo.
echo Setup complete.
echo Start the app with:
echo   launch.bat
echo or:
echo   %PYTHON_CMD% launch.py
echo.
pause
