@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run install_and_run.bat once before setting up voice.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r voice-requirements.txt
if errorlevel 1 goto fail
if not exist "models\vosk-model-small-en-us-0.15" (
  mkdir models 2>nul
  echo Downloading the offline English speech model. This requires internet once.
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip' -OutFile 'models\vosk-model.zip'"
  if errorlevel 1 goto fail
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -Force 'models\vosk-model.zip' 'models'"
  if errorlevel 1 goto fail
  del "models\vosk-model.zip"
)
echo Offline voice components installed. Restart Vice.
pause
exit /b 0
:fail
echo Voice setup failed. Check internet, microphone permissions and Python compatibility.
pause
exit /b 1
