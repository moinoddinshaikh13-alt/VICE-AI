@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found. Run install_and_run.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r system-requirements.txt
if errorlevel 1 (
  echo Optional system extras failed to install.
  pause
  exit /b 1
)
echo System intelligence, audio volume and display brightness dependencies installed.
echo OCR additionally requires the Tesseract OCR engine installed on Windows.
pause
endlocal
