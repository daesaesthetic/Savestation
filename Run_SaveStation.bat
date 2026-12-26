@echo off
title SaveStation
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 "%~dp0savestation.py"
) else (
    python "%~dp0savestation.py"
)
set "APP_EXIT=%ERRORLEVEL%"
if not "%APP_EXIT%"=="0" (
    echo.
    echo SaveStation exited with code %APP_EXIT%.
    pause
)
