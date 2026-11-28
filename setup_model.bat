@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found. Run install_and_run.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" setup_model.py
if errorlevel 1 pause
endlocal
