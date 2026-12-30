@echo off
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
if exist ".venv\Scripts\python.exe" (
  set "PY=.venv\Scripts\python.exe"
) else (
  set "PY=python"
  if exist "..\..\work\watch_locked\llama_cpp" set "PYTHONPATH=%CD%\..\..\work\watch_locked"
)
"%PY%" repair_demo.py
if errorlevel 1 (
  echo See README.md for installation steps.
  pause
  exit /b 1
)
start "" "examples\repair\report.html"
