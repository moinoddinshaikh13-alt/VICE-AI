@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found. Run install_and_run.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r system-requirements-pinned.txt
if errorlevel 1 (
  echo Pinned system extras could not be installed.
  pause
  exit /b 1
)
echo Pinned Windows system extras installed. Restart VICE.
pause
endlocal
