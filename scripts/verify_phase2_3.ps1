$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Host "VICE virtual environment not found. Run install_and_run.bat first." -ForegroundColor Red
    exit 2
}

Write-Host "== VICE Phase 2/3: Python compile check ==" -ForegroundColor Cyan
& $Python -m compileall -q (Join-Path $RepoRoot "main.py") (Join-Path $RepoRoot "vice") (Join-Path $RepoRoot "tests")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "== VICE Phase 2/3: Full automated test suite ==" -ForegroundColor Cyan
Push-Location $RepoRoot
try {
    & $Python -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}

Write-Host "== Optional Piper runtime ==" -ForegroundColor Cyan
& $Python -c "import importlib.util; print('Piper installed:', importlib.util.find_spec('piper') is not None)"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Automated checks passed. Actual microphone, speaker, Piper playback, Windows fallback, and voice-switching acceptance still require a live VICE session." -ForegroundColor Green
