@echo off
REM Cognitive Nexus AI - Developer launcher
setlocal

set "PYTHON_CMD="
python --version >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=python"

if not defined PYTHON_CMD (
    py --version >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=py"
)

echo.
echo ========================================
echo   Cognitive Nexus AI - Launcher
echo ========================================
echo.

if not defined PYTHON_CMD (
    echo Python was not found in this terminal.
    echo Install Python 3 from: https://www.python.org/downloads/windows/
    echo During install, enable "Add python.exe to PATH".
    pause
    exit /b 1
)

if not exist "launch.py" (
    echo launch.py not found.
    echo Run this script from the project directory.
    pause
    exit /b 1
)

echo Starting Cognitive Nexus AI...
echo The app will open at http://localhost:8501
echo Press Ctrl+C to stop the server.
echo.

%PYTHON_CMD% launch.py
