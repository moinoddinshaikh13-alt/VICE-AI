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

echo Installing optional Windows Core Audio and Sherpa-ONNX support...
".venv\Scripts\python.exe" -m pip install -r voice-optional-requirements.txt
if errorlevel 1 echo Warning: Optional Core Audio/KWS packages could not be installed. PortAudio and Vosk fallbacks will be used where possible.

set "VOICE_DIR=%LOCALAPPDATA%\ViceAI\voices"
if "%LOCALAPPDATA%"=="" set "VOICE_DIR=models\piper"
if not exist "%VOICE_DIR%" mkdir "%VOICE_DIR%"

echo.
echo VICE can install six optional offline neural voices (English US/UK and Hindi).
echo Each voice model uses additional disk space and requires an internet connection once.
set /p "INSTALL_PIPER=Install Piper and download the optional voice pack now? [Y/N]: "
if /I not "%INSTALL_PIPER%"=="Y" goto skip_piper

".venv\Scripts\python.exe" -m pip install -r piper-requirements.txt
if errorlevel 1 (
  echo Warning: Piper could not be installed. Continuing with Windows TTS.
  goto piper_done
)

set "PIPER_FAILED="
for %%V in (en_US-amy-medium en_US-ryan-medium en_GB-alba-medium en_GB-alan-medium hi_IN-pratham-medium hi_IN-priyamvada-medium) do (
  echo Installing voice %%V...
  ".venv\Scripts\python.exe" -m piper.download_voices %%V --download-dir "%VOICE_DIR%"
  if errorlevel 1 set "PIPER_FAILED=1"
)
if defined PIPER_FAILED echo Warning: One or more Piper voices failed to download. Installed voices remain usable.
if not defined PIPER_FAILED echo Piper voice pack installed in "%VOICE_DIR%".
goto piper_done

:skip_piper
echo Piper installation skipped. Windows TTS remains available as a fallback.

:piper_done
echo.
set "SHERPA_READY=0"
echo Preparing the offline open-vocabulary wake-word detector...
".venv\Scripts\python.exe" setup_wakeword_model.py
if errorlevel 1 (
  echo Warning: Sherpa KWS setup failed. Trying the Vosk compatibility fallback.
) else (
  set "SHERPA_READY=1"
)

set "VAD_READY=0"
set "SHERPA_RUNTIME_READY=0"
".venv\Scripts\python.exe" -c "import sherpa_onnx" >nul 2>&1
if not errorlevel 1 set "SHERPA_RUNTIME_READY=1"
echo Preparing the local Silero speech-boundary detector...
".venv\Scripts\python.exe" setup_vad_model.py
if errorlevel 1 (
  echo Warning: Silero VAD setup failed. VICE will use adaptive RMS speech detection.
) else if not "%SHERPA_RUNTIME_READY%"=="1" (
  echo Warning: Silero model cached, but Sherpa-ONNX runtime is unavailable. Adaptive RMS will be used.
) else (
  set "VAD_READY=1"
)

set "MODEL_DIR=models\vosk-model-small-en-us-0.15"
set "MODEL_ARCHIVE=models\vosk-model.zip"

rem A directory alone does not prove that the Vosk model extracted completely.
if exist "%MODEL_DIR%\am\final.mdl" if exist "%MODEL_DIR%\conf\model.conf" if exist "%MODEL_DIR%\graph\Gr.fst" if exist "%MODEL_DIR%\graph\HCLr.fst" goto ready

echo Vosk model is missing or incomplete. Preparing a clean model download.
if exist "%MODEL_DIR%" rmdir /s /q "%MODEL_DIR%"
if exist "%MODEL_ARCHIVE%" del /q "%MODEL_ARCHIVE%"
if not exist "models" mkdir "models"

echo Downloading the offline English speech model. This requires internet once.
powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip' -OutFile 'models\vosk-model.zip'"
if errorlevel 1 goto vosk_download_failed
powershell -NoProfile -Command "Expand-Archive -LiteralPath 'models\vosk-model.zip' -DestinationPath 'models' -Force"
if errorlevel 1 goto vosk_download_failed
if exist "%MODEL_ARCHIVE%" del /q "%MODEL_ARCHIVE%"

if not exist "%MODEL_DIR%\am\final.mdl" goto incomplete
if not exist "%MODEL_DIR%\conf\model.conf" goto incomplete
if not exist "%MODEL_DIR%\graph\Gr.fst" goto incomplete
if not exist "%MODEL_DIR%\graph\HCLr.fst" goto incomplete

:ready
echo Offline speech recognition is installed.
if "%SHERPA_READY%"=="1" echo Sherpa-ONNX is ready as the primary wake-word detector.
if not "%SHERPA_READY%"=="1" echo Vosk is ready as the compatibility wake-word fallback.
if "%VAD_READY%"=="1" echo Silero VAD is ready for neural speech-boundary detection.
if not "%VAD_READY%"=="1" echo Adaptive RMS speech detection will be used instead of Silero VAD.
echo Piper voices are available when downloaded.
echo Restart VICE, open Settings, and choose Voice to preview and select a voice.
echo Wake-word listening remains opt-in; enable it only when you want VICE to listen.
pause
exit /b 0

:incomplete
echo The downloaded Vosk archive did not contain the expected model files.
if exist "%MODEL_DIR%" rmdir /s /q "%MODEL_DIR%"
goto vosk_download_failed

:vosk_download_failed
echo Warning: Vosk fallback model is unavailable.
if exist "%MODEL_DIR%" rmdir /s /q "%MODEL_DIR%"
if exist "%MODEL_ARCHIVE%" del /q "%MODEL_ARCHIVE%"
if "%SHERPA_READY%"=="1" goto ready
goto fail

:fail
echo Voice setup did not complete. Check internet access, microphone permissions and Python compatibility.
pause
exit /b 1
