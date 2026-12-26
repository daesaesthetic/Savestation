@echo off
title Save Studio
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 "%~dp0save_studio.py"
) else (
    python "%~dp0save_studio.py"
)
set "APP_EXIT=%ERRORLEVEL%"
if not "%APP_EXIT%"=="0" (
    echo.
    echo Save Studio exited with code %APP_EXIT%.
    pause
)
