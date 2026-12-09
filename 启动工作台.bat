@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo   Lumen Studio
echo   - the page will open in your browser
echo   - press Ctrl+C in this window to stop the server
echo.

python studio\app.py
pause
