@echo off
REM Cognitive Nexus AI - Build executable

echo.
echo ========================================
echo   Cognitive Nexus AI - Build Executable
echo ========================================
echo.

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Install Python from https://python.org
    pause
    exit /b 1
)

if not exist "cognitive_nexus_ai.py" (
    echo ERROR: cognitive_nexus_ai.py not found
    echo Run this script from the project directory
    pause
    exit /b 1
)

echo Installing packaging dependencies...
python -m pip install -r requirements_packaging.txt --quiet --upgrade

if not exist "icon.ico" (
    echo icon.ico not found, attempting to generate it...
    python create_icon.py
)

echo Cleaning previous builds...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"

echo Building executable...
python -m PyInstaller cognitive_nexus_ai.spec --clean --noconfirm

if exist "dist\CognitiveNexusAI\CognitiveNexusAI.exe" (
    echo.
    echo Build completed successfully.
    echo Executable: dist\CognitiveNexusAI\CognitiveNexusAI.exe
    echo.
    echo Package size summary:
    python package_size_report.py dist\CognitiveNexusAI
    echo.
    explorer "dist\CognitiveNexusAI"
) else (
    echo.
    echo Build failed. Review the output above.
    pause
    exit /b 1
)

pause
