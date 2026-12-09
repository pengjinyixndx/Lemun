@echo off
chcp 65001 >nul
cd /d "%~dp0"

set SCENE=scenes\stilllife.py
set OUT=out\demo.png

echo.
echo   Lumen - rendering %SCENE%
echo   size 400x300, 32 spp, all CPU cores
echo.

python -m lumen.cli --scene %SCENE% --out %OUT% --width 400 --height 300 --spp 32
if errorlevel 1 goto fail

echo.
echo   Done -^> %OUT%
start "" "%OUT%"
pause
exit /b 0

:fail
echo.
echo   Render failed.
echo   Make sure Python is installed and these packages exist:
echo       pip install numpy pillow
pause
exit /b 1
