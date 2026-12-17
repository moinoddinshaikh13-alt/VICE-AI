@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Run install_and_run.bat once before setting up ASR models.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -c "import sherpa_onnx" >nul 2>&1
if errorlevel 1 (
  echo Run setup_voice_model.bat first so the Sherpa-ONNX runtime required by Parakeet is installed.
  pause
  exit /b 1
)

echo.
echo This installs two optional local speech models:
echo   Qwen3-ASR 0.6B - multilingual, including Hindi
echo   NVIDIA Parakeet TDT 0.6B v3 - English and supported European languages
echo.
echo Qwen uses a separate Python 3.12 environment and a separate model cache.
echo The downloads require several gigabytes of disk space and an internet connection.
echo Existing model caches are reused on future VICE updates.
echo.
set /p "INSTALL_ASR=Continue with Qwen3-ASR and Parakeet installation? [Y/N]: "
if /I not "%INSTALL_ASR%"=="Y" goto cancelled

".venv\Scripts\python.exe" setup_asr_models.py --all
if errorlevel 1 goto failed

echo.
echo Both ASR model installations completed.
pause
exit /b 0

:cancelled
echo ASR model installation cancelled. Faster-Whisper remains available.
pause
exit /b 0

:failed
echo One or more ASR model installations failed. Any successfully installed model was retained.
echo Check the error above and rerun this script; completed downloads are cached.
pause
exit /b 1
