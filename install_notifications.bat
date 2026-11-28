@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found. Run install_and_run.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r notification-requirements.txt
if errorlevel 1 (
  echo Windows toast notification dependency could not be installed.
  pause
  exit /b 1
)
echo Optional Windows toast notifications installed. Restart VICE.
pause
endlocal
