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

set "MODEL_DIR=models\vosk-model-small-en-us-0.15"
set "MODEL_ARCHIVE=models\vosk-model.zip"

rem A directory alone does not prove that the Vosk model extracted completely.
if exist "%MODEL_DIR%\am\final.mdl" if exist "%MODEL_DIR%\conf\model.conf" if exist "%MODEL_DIR%\graph\words.txt" goto ready

echo Vosk model is missing or incomplete. Preparing a clean model download.
if exist "%MODEL_DIR%" rmdir /s /q "%MODEL_DIR%"
if exist "%MODEL_ARCHIVE%" del /q "%MODEL_ARCHIVE%"
if not exist "models" mkdir "models"

echo Downloading the offline English speech model. This requires internet once.
powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip' -OutFile 'models\vosk-model.zip'"
if errorlevel 1 goto fail
powershell -NoProfile -Command "Expand-Archive -LiteralPath 'models\vosk-model.zip' -DestinationPath 'models' -Force"
if errorlevel 1 goto fail
if exist "%MODEL_ARCHIVE%" del /q "%MODEL_ARCHIVE%"

if not exist "%MODEL_DIR%\am\final.mdl" goto incomplete
if not exist "%MODEL_DIR%\conf\model.conf" goto incomplete
if not exist "%MODEL_DIR%\graph\words.txt" goto incomplete

:ready
echo Offline voice components and the complete Vosk model are installed.
echo Restart VICE, then use the wake-word control to enable listening.
pause
exit /b 0

:incomplete
echo The downloaded Vosk archive did not contain the expected model files.
if exist "%MODEL_DIR%" rmdir /s /q "%MODEL_DIR%"
goto fail

:fail
echo Voice setup did not complete. Check internet access, microphone permissions and Python compatibility.
pause
exit /b 1
