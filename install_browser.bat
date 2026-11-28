@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found.
  echo Run install_and_run.bat once, then run this installer again.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r browser-requirements.txt
if errorlevel 1 (
  echo Playwright package installation failed.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 (
  echo Chromium installation failed. Check your internet connection and try again.
  pause
  exit /b 1
)
echo.
echo VICE isolated browser support is installed.
echo Restart VICE before using /browser commands.
pause
endlocal
