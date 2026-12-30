@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Create the virtual environment and install requirements as described in README.md.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -E -s -X utf8 repair_demo.py
if errorlevel 1 (
  echo See README.md for installation steps.
  pause
  exit /b 1
)
start "" "examples\repair\report.html"
