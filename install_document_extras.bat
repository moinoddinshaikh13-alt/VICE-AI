@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found. Run install_and_run.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r document-requirements.txt
if errorlevel 1 (
  echo Optional document dependencies failed to install.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install --no-deps -r pdf-requirements.txt
if errorlevel 1 (
  echo Optional searchable PDF engine failed to install.
  pause
  exit /b 1
)
echo XLSX extraction and searchable PDF export support are installed. Restart VICE.
pause
endlocal
