@echo off
TITLE Hands-Free Assistant Launcher
echo ==================================================
echo      INITIALIZING HANDS-FREE ASSISTANT
echo ==================================================

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python from python.org and check "Add to PATH".
    pause
    exit
)

:: Install libraries
echo.
echo [1/2] Checking and installing libraries...
pip install -r requirements.txt

:: Run the main assistant
echo.
echo [2/2] Launching Assistant...
echo Press Ctrl+C to stop.
echo.
python assistant.py

pause