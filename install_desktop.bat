    @echo off
    setlocal
    cd /d "%~dp0"
    if not exist ".venv\Scripts\python.exe" (
      echo VICE virtual environment not found. Run install_and_run.bat first.
      pause
      exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install -r desktop-requirements.txt
    if errorlevel 1 (
      echo Optional Windows desktop dependencies failed to install.
      pause
      exit /b 1
    )
    where tesseract >nul 2>nul
    if errorlevel 1 (
      echo [INFO] Tesseract OCR engine was not detected.
      echo Visual OCR automation requires the free Tesseract executable on PATH.
      echo Install Tesseract OCR separately, then restart VICE.
    ) else (
      echo Tesseract OCR engine detected.
    )
    echo Optional Windows desktop controls are installed. Restart VICE.
    pause
    endlocal
