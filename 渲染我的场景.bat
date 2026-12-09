@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo   Lumen - rendering scenes\my_scene.py
echo   edit that file, then run this again
echo.

python -m lumen.cli --scene scenes\my_scene.py --out out\mine.png --width 500 --height 375 --spp 64
if errorlevel 1 goto fail

echo.
echo   Done -^> out\mine.png
start "" "out\mine.png"
pause
exit /b 0

:fail
echo.
echo   Render failed. Check Python and: pip install numpy pillow
pause
exit /b 1
