@echo off
rem Windows launcher - double-click to start the screener.
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python 3 is required. Install it from https://www.python.org/downloads/
  echo IMPORTANT: check "Add python.exe to PATH" in the installer.
  pause
  exit /b 1
)

if not exist .venv (
  echo First run - setting up, this takes a minute...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt

set URL=http://127.0.0.1:5000
echo Starting Pre-Market Screener at %URL%  (close this window to stop)
start "" %URL%
python app.py
