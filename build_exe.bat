@echo off
REM Builds dist\GestureControl.exe on Windows (Python 3.14 with requirements.txt installed).
chcp 65001 >nul
python -m pip install pyinstaller || goto error
python -m src.hand_detector || goto error
python -m PyInstaller --noconfirm GestureControl.spec || goto error
dist\GestureControl.exe --selftest || goto error
echo.
echo Done: dist\GestureControl.exe
pause
exit /b 0
:error
echo Build failed.
pause
exit /b 1
