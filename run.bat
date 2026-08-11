@echo off
setlocal EnableDelayedExpansion
title YouTube Competitor Analyzer
cd /d "%~dp0"

echo.
echo  ==============================================================
echo    YouTube Competitor Analyzer
echo    Local research dashboard for YouTube channels and videos
echo  ==============================================================
echo.

REM ---------------------------------------------------------------
REM 1. Locate Python
REM ---------------------------------------------------------------
set "PYCMD="
where py >nul 2>&1 && set "PYCMD=py -3"
if not defined PYCMD (
    where python >nul 2>&1 && set "PYCMD=python"
)
if not defined PYCMD (
    echo  [X] Python was not found on this computer.
    echo.
    echo      Install Python 3.10 or newer from https://www.python.org/downloads/
    echo      During installation tick "Add Python to PATH".
    echo.
    pause
    exit /b 1
)
echo  [1/4] Python found.

REM ---------------------------------------------------------------
REM 2. Create the local virtual environment on first run
REM ---------------------------------------------------------------
if not exist ".venv\Scripts\python.exe" (
    echo  [2/4] First run - creating a local Python environment...
    %PYCMD% -m venv .venv
    if errorlevel 1 (
        echo  [X] Could not create the virtual environment.
        pause
        exit /b 1
    )
    set "FRESH=1"
) else (
    echo  [2/4] Local environment ready.
)

set "VPY=.venv\Scripts\python.exe"

REM ---------------------------------------------------------------
REM 3. Install / verify dependencies
REM ---------------------------------------------------------------
"%VPY%" -c "import fastapi, uvicorn, jinja2, yt_dlp" >nul 2>&1
if errorlevel 1 (
    echo  [3/4] Installing required packages - this happens once and may take a minute...
    "%VPY%" -m pip install --upgrade pip --quiet
    "%VPY%" -m pip install -r requirements.txt --quiet
    if errorlevel 1 (
        echo  [X] Package installation failed. Check your internet connection.
        pause
        exit /b 1
    )
) else (
    echo  [3/4] All packages installed.
)

REM ---------------------------------------------------------------
REM 4. Launch - the app opens your browser automatically
REM ---------------------------------------------------------------
echo  [4/4] Starting the application...
echo.
echo      The dashboard will open in your browser automatically.
echo      If it does not, open:  http://localhost:8420
echo.
echo      KEEP THIS WINDOW OPEN while you use the app.
echo      Press Ctrl+C or close this window to stop.
echo.

"%VPY%" -m app.main

echo.
echo  The application has stopped.
pause
