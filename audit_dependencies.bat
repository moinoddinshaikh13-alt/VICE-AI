@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found. Run install_and_run.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r dev-security-requirements.txt
if errorlevel 1 exit /b 1
if not exist "docs" mkdir "docs"
copy /b requirements.txt+system-requirements-pinned.txt+security-requirements.txt+notification-requirements.txt .audit-requirements.tmp >nul
".venv\Scripts\pip-audit.exe" -r .audit-requirements.tmp --format json --output docs\pip-audit.json
set VULN_RESULT=%ERRORLEVEL%
".venv\Scripts\pip-audit.exe" -r .audit-requirements.tmp --format cyclonedx-json --output docs\sbom.cdx.json
set SBOM_RESULT=%ERRORLEVEL%
del .audit-requirements.tmp >nul 2>nul
if not "%SBOM_RESULT%"=="0" (
  echo SBOM generation failed. Check package-index connectivity and pip-audit output.
  exit /b %SBOM_RESULT%
)
if not "%VULN_RESULT%"=="0" (
  echo Vulnerabilities were reported or audit did not complete. Review docs\pip-audit.json.
  exit /b %VULN_RESULT%
)
echo Dependency audit completed with no reported known vulnerabilities.
echo SBOM: docs\sbom.cdx.json
endlocal
