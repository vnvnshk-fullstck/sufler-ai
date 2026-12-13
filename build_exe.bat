@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   Sborka Sufler AI v edinyy .exe fayl
echo ============================================
echo.
if not exist ".venv\Scripts\python.exe" (
    echo Sozdayu okruzhenie...
    py -3 -m venv .venv || python -m venv .venv
)
echo Ustanavlivayu zavisimosti...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller lameenc
echo.
echo Sobirayu .exe (eto zaymet 1-3 minuty)...
".venv\Scripts\pyinstaller.exe" --noconfirm --clean --windowed --onefile ^
    --name "SuflerAI" ^
    --icon "app\assets\logo.ico" ^
    --version-file "version.txt" ^
    --optimize 2 ^
    --add-data "app\assets;app\assets" ^
    --collect-all google.genai ^
    --collect-all google.ai ^
    --hidden-import pyaudiowpatch ^
    --hidden-import lameenc ^
    --hidden-import mss ^
    --collect-all PIL ^
    --exclude-module tkinter ^
    --exclude-module matplotlib ^
    --exclude-module pytest ^
    main.py
echo.
if exist "dist\SuflerAI.exe" (
    echo ============================================
    echo   Gotovo:  dist\SuflerAI.exe
    echo   Etot fayl mozhno vykladyvat v kanal.
    echo   Python polzovatelyu ne nuzhen.
    echo ============================================
    explorer dist
) else (
    echo OSHIBKA: sborka ne udalas. Smotrite soobshcheniya vyshe.
)
pause
