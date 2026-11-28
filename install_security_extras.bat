@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found. Run install_and_run.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r security-requirements.txt
if errorlevel 1 (
  echo SQLCipher security dependency could not be installed.
  echo Check that your Python version and Windows architecture have a compatible wheel.
  pause
  exit /b 1
)
echo SQLCipher dependency installed. VICE database encryption is NOT enabled automatically.
echo Back up your data and use the documented migration workflow only after reading the security notes.
pause
endlocal
