@echo off
REM One-click starter voor de Herinneringen demo-app (Windows).
REM Maakt een venv aan, installeert dependencies, start de server en opent de browser.

setlocal
cd /d "%~dp0"

echo === Herinneringen demo-app ===
echo.

REM Detecteer Python
where python >nul 2>nul
if errorlevel 1 (
    echo [FOUT] Python staat niet in je PATH. Installeer Python 3.10+ van https://python.org
    pause
    exit /b 1
)

REM Venv aanmaken als die nog niet bestaat
if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Virtuele omgeving aanmaken ^(.venv^)...
    python -m venv .venv
    if errorlevel 1 (
        echo [FOUT] Kon .venv niet aanmaken.
        pause
        exit /b 1
    )
) else (
    echo [1/3] Virtuele omgeving bestaat al ^(.venv^).
)

REM Dependencies installeren
echo [2/3] Dependencies installeren...
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
if errorlevel 1 (
    echo [FOUT] Kon dependencies niet installeren.
    pause
    exit /b 1
)

REM Browser openen na 2s en server starten
echo [3/3] Server starten op http://127.0.0.1:5000
echo.
echo Druk Ctrl+C in dit venster om de server te stoppen.
echo.
start "" timeout /t 2 /nobreak >nul ^&^& start "" http://127.0.0.1:5000
".venv\Scripts\python.exe" app.py

endlocal
