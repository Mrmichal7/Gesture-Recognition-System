@echo off
chcp 65001 >nul
echo ============================================================
echo   Konfiguracja srodowiska - System rozpoznawania gestow dloni
echo ============================================================

REM Szukamy Pythona 3.11 (zalecany), potem 3.12, 3.10
set PY=
py -3.11 --version >nul 2>&1 && set "PY=py -3.11"
if not defined PY (py -3.12 --version >nul 2>&1 && set "PY=py -3.12")
if not defined PY (py -3.10 --version >nul 2>&1 && set "PY=py -3.10")

if not defined PY (
  echo BLAD: nie znaleziono Pythona 3.10 - 3.12.
  echo Zainstaluj Python 3.11 z https://www.python.org/downloads/
  pause
  exit /b 1
)

echo Uzywam: %PY%
echo.
echo [1/3] Tworzenie srodowiska wirtualnego .venv
%PY% -m venv .venv || goto blad

echo [2/3] Instalacja bibliotek z requirements.txt
.venv\Scripts\python -m pip install --upgrade pip >nul
.venv\Scripts\python -m pip install -r requirements.txt || goto blad

echo [3/3] Test srodowiska
.venv\Scripts\python test_srodowiska.py

echo.
echo Gotowe. Podglad kamery:  .venv\Scripts\python podglad_kamery.py
pause
exit /b 0

:blad
echo Wystapil blad podczas instalacji.
pause
exit /b 1
