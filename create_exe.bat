@echo off
REM ============================================================
REM  Builds StaffAttendance.exe from app.py using PyInstaller.
REM  Usage: double-click, or run "create_exe.bat" in a terminal.
REM  Output: exe\StaffAttendance.exe
REM ============================================================
setlocal
cd /d "%~dp0"

echo.
echo === Staff Attendance: building the .exe ===
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python was not found on PATH.
    echo Install Python 3.10 or newer from https://www.python.org and tick "Add python.exe to PATH".
    goto :fail
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment in .venv ...
    python -m venv .venv
    if errorlevel 1 goto :fail
)

echo Installing build requirements ...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo Running PyInstaller ...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name StaffAttendance app.py
if errorlevel 1 goto :fail

if not exist exe mkdir exe
copy /y "dist\StaffAttendance.exe" "exe\StaffAttendance.exe" >nul
if errorlevel 1 goto :fail

echo.
echo SUCCESS: exe\StaffAttendance.exe
echo (The app creates attendance.db next to the .exe the first time it runs.)
if /i not "%~1"=="nopause" pause
exit /b 0

:fail
echo.
echo BUILD FAILED - see the messages above.
if /i not "%~1"=="nopause" pause
exit /b 1
